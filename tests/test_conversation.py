"""Уся розмова через справжній диспетчер aiogram і підставний Telegram."""

import io
import itertools
from datetime import UTC, date, datetime

import pytest
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.methods import AnswerCallbackQuery, SendDocument, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, Update, User
from cryptography.fernet import Fernet
from pypdf import PdfReader

from bot import messages as t
from bot.handlers import build_dispatcher
from bot.service import Service
from bot.storage import Storage

BIRTH = "15.06.1990, 14:30, Київ"
IDS = itertools.count(1)


class FakeTelegram(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls = []

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, SendMessage | SendDocument):
            return Message(
                message_id=next(IDS),
                date=datetime.now(UTC),
                chat=Chat(id=method.chat_id, type="private"),
                text=getattr(method, "text", None),
            ).as_(bot)
        return True

    async def stream_content(self, *args, **kwargs):
        yield b""

    async def close(self):
        pass


class FakeWriter:
    def __init__(self, before=lambda: None):
        self.facts, self.before = [], before

    async def full(self, facts):
        self.facts.append(facts)
        self.before()
        questions = ["Чи <b> безпечно?", "Два?", "Три?", "Чотири?"]
        return ["Профіль від ШІ & <тест>."] * 3, dict.fromkeys(
            ("purpose", "love", "money", "work"), questions
        )

    async def more(self, facts, sphere, seen):
        return [f"Нове {len(seen)}?"] * 4


class Person:
    def __init__(self, cities, writer=None, monthly=100, person=7):
        self.storage = Storage(":memory:", Fernet.generate_key())
        self.telegram = FakeTelegram()
        self.bot = Bot("1:test", self.telegram, default=DefaultBotProperties(parse_mode="HTML"))
        self.dispatcher = build_dispatcher(
            Service(self.storage, writer, monthly), cities, ai=bool(writer)
        )
        self.user = User(id=person, is_bot=False, first_name="Тест")
        self.chat = Chat(id=person, type="private")

    async def _feed(self, **update):
        self.telegram.calls.clear()
        await self.dispatcher.feed_update(self.bot, Update(update_id=next(IDS), **update))
        return "\n".join(c.text for c in self.telegram.calls if isinstance(c, SendMessage))

    def _message(self, text):
        return Message(
            message_id=next(IDS),
            date=datetime.now(UTC),
            chat=self.chat,
            from_user=self.user,
            text=text,
        )

    async def says(self, text):
        return await self._feed(message=self._message(text))

    async def taps(self, data):
        query = CallbackQuery(
            id="1",
            from_user=self.user,
            chat_instance="1",
            data=data,
            message=self._message("-"),
        )
        return await self._feed(callback_query=query)

    def buttons(self):
        return [
            button.callback_data
            for call in self.telegram.calls
            if isinstance(call, SendMessage) and call.reply_markup
            for row in call.reply_markup.inline_keyboard
            for button in row
        ]

    async def with_profile(self):
        await self.says("/start")
        await self.taps("agree")
        await self.says(BIRTH)
        return await self.taps("confirm")


async def test_whole_path_without_ai(cities):
    p = Person(cities)
    assert "нікуди не передаються" in await p.says("/start")
    assert p.buttons() == ["agree"]
    assert await p.taps("agree") == t.ASK_BIRTH
    assert "15 червня 1990, 14:30, Київ, Україна" in await p.says(BIRTH)

    answer = await p.taps("confirm")
    assert "Ключовий архетип: Невинний" in answer and "Додаткові: Опікун, Коханець" in answer
    assert t.PROFILE_END in answer and "Гроші й безпека" in answer and "Плутон" in answer
    assert p.buttons()[0] == "ask:money" and p.buttons()[-1] == "ask:all"

    first = await p.taps("ask:love")
    assert "4. " in first and "5. " not in first
    assert "16. " in await p.taps("ask:all")

    await p.taps("pdf:all")
    [document] = [c for c in p.telegram.calls if isinstance(c, SendDocument)]
    text = "\n".join(x.extract_text() for x in PdfReader(io.BytesIO(document.document.data)).pages)
    assert "Стосунки та любов" in text and "16." in text

    sets = [first] + [await p.taps("more:love") for _ in range(3)]
    assert len({s.split(t.QUESTIONS_END)[0] for s in sets[:3]}) == 3
    assert await p.taps("more:love") == t.LIMIT


async def test_step_by_step_with_city_choice_and_no_time(cities):
    p = Person(cities)
    await p.says("/start")
    await p.taps("agree")
    assert await p.says("Біла Церква") == t.ASK_DAY
    assert await p.says("15.06.1990") == t.ASK_TIME
    assert await p.taps("notime") == t.CHOOSE_CITY
    second = p.buttons()[1]
    assert "Закарпатська" in await p.taps(second)
    # Правка перед підтвердженням
    assert "час невідомий, Одеса" in await p.says("Одеса, Україна")
    answer = await p.taps("confirm")
    assert t.PROFILE_NO_TIME in answer and "дім" not in answer.replace(t.PROFILE_NO_TIME, "")


async def test_wrong_input_is_explained(cities):
    p = Person(cities)
    await p.says("/start")
    await p.taps("agree")
    assert await p.says("31.02.1990") == t.BAD_INPUT["date"]
    assert await p.says("15.06.1890") == t.BAD_YEAR
    assert await p.says(f"01.01.{date.today().year - 10}") == t.TOO_YOUNG
    assert "Абракадабра" in await p.says("Абракадабра")
    assert await p.says("26.03.2000 03:30 Київ") == t.NONEXISTENT_TIME
    assert "04:30" in await p.says("04:30")


async def test_ai_gets_no_personal_data_and_output_is_escaped(cities):
    writer = FakeWriter()
    p = Person(cities, writer)
    assert "Claude" in await p.says("/start")
    answer = await p.with_profile()
    assert "&amp; &lt;тест&gt;" in answer
    assert "&lt;b&gt;" in await p.taps("ask:love")
    assert "Нове 4?" in await p.taps("more:love")
    sent = str(writer.facts)
    assert not any(x in sent for x in ("1990", "14:30", "Київ", "Тест", "50.4", "30.5"))


async def test_monthly_limit_falls_back_to_ready_texts(cities):
    answer = await Person(cities, FakeWriter(), monthly=0).with_profile()
    assert "Профіль від ШІ" not in answer and "натякає" in answer


async def test_data_is_encrypted_and_deleted(cities):
    p = Person(cities)
    await p.with_profile()
    await p.taps("hit:1")
    dump = "\n".join(p.storage._db.iterdump())
    assert "Київ" not in dump and "1990" not in dump
    assert await p.says("/delete") == t.DELETE
    assert await p.taps("wipe") == t.DELETED
    for table in ("person", "feedback"):
        assert p.storage._db.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)
    assert await p.says("/profile") == t.NO_PROFILE


async def test_deleting_while_ai_writes_leaves_nothing(cities):
    p = Person(cities, FakeWriter(before=lambda: p.storage.delete(7)))
    assert await p.with_profile() == t.WORKING
    assert p.storage.load(7) is None


@pytest.mark.parametrize("tap", ["confirm", "city:1", "ask:love", "ask:zzz", "more:all", "old"])
async def test_outdated_buttons(cities, tap):
    p = Person(cities)
    await p.taps(tap)
    assert any(
        isinstance(c, AnswerCallbackQuery) and c.text == t.OUTDATED for c in p.telegram.calls
    )


async def test_crisis_stops_the_conversation(cities):
    p = Person(cities)
    await p.says("/start")
    await p.taps("agree")
    assert await p.says("15.06.1990 не хочу жити") == t.CRISIS
    assert await p.says("Київ") == t.NO_PROFILE


async def test_messages_fit_telegram(cities):
    p = Person(cities)
    await p.with_profile()
    await p.taps("ask:all")
    assert all(len(c.text) < 4096 for c in p.telegram.calls if isinstance(c, SendMessage))
