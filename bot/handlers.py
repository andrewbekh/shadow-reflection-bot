"""Розмова в Telegram."""

from __future__ import annotations

import logging
from datetime import date, time
from html import escape

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    ErrorEvent,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.utils.chat_action import ChatActionSender

from . import messages as t
from .birth import BadInput, format_day, parse
from .chart import NonexistentTime, to_utc
from .cities import Cities
from .pdf import questions_pdf
from .profile import POINTS, SPHERES, first_sphere
from .safety import looks_like_crisis
from .service import Service

log = logging.getLogger(__name__)
ADULT = 18


class Form(StatesGroup):
    birth = State()


def keyboard(*rows: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=text, callback_data=data) for text, data in row]
            for row in rows
        ]
    )


def is_adult(day: date) -> bool:
    today = date.today()
    return today.year - day.year - ((today.month, today.day) < (day.month, day.day)) >= ADULT


def birth_line(birth: dict) -> str:
    at = birth["at"] or "час невідомий"
    return escape(f"{format_day(date.fromisoformat(birth['day']))}, {at}, {birth['place']}")


def questions_text(record: dict, spheres: list[str]) -> str:
    blocks, number = [], 0
    for sphere in spheres:
        lines = [f"<b>{SPHERES[sphere]}</b>"]
        for question in record["questions"][sphere]:
            number += 1
            lines.append(f"{number}. {escape(question)}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def build_dispatcher(service: Service, cities: Cities, *, ai: bool) -> Dispatcher:
    router = Router()
    router.message.filter(F.chat.type == ChatType.PRIVATE)
    router.callback_query.filter(F.message.chat.type == ChatType.PRIVATE)
    storage = service.storage
    busy: set[int] = set()

    # Показ готового

    async def show_menu(message: Message) -> None:
        await message.answer(
            t.ALREADY,
            reply_markup=keyboard(
                [(t.SHOW_SPHERES, "spheres"), (t.SHOW_PROFILE, "profile")], [(t.NEW_DATA, "new")]
            ),
        )

    async def show_profile(message: Message, record: dict) -> None:
        key, *others = record["archetypes"]
        parts = [
            f"<b>Ключовий архетип: {escape(key)}</b>\nДодаткові: {escape(', '.join(others))}",
            *map(escape, record["profile"]),
        ]
        if not record["birth"]["at"]:
            parts.append(f"<i>{t.PROFILE_NO_TIME}</i>")
        parts.append(f"<i>{t.PROFILE_END}</i>")
        await message.answer("\n\n".join(parts))

    async def show_spheres(message: Message, record: dict) -> None:
        first = first_sphere(service.chart(record["birth"]))
        hint = (
            t.SPHERES_FIRST.format(sphere=SPHERES[first[0]], planet=POINTS[first[1]])
            if first
            else ""
        )
        await message.answer(
            t.SPHERES_INTRO.format(first=hint),
            reply_markup=keyboard(
                *[[(SPHERES[s], f"ask:{s}")] for s in record["order"]],
                [(t.ALL_SPHERES, "ask:all")],
            ),
        )

    async def show_questions(message: Message, record: dict, sphere: str) -> None:
        spheres = record["order"] if sphere == "all" else [sphere]
        await message.answer(questions_text(record, spheres))
        again = [(t.OTHER, "spheres")]
        if sphere != "all":
            again.insert(0, (t.MORE, f"more:{sphere}"))
        await message.answer(
            t.QUESTIONS_END,
            reply_markup=keyboard(
                [(t.HIT, "hit:1"), (t.MISS, "hit:0")], [(t.DOWNLOAD, f"pdf:{sphere}")], again
            ),
        )

    # Дані народження

    async def advance(message: Message, state: FSMContext) -> None:
        """Питає перше, чого бракує, або просить підтвердити."""
        data = await state.get_data()
        if "day" not in data:
            await message.answer(t.ASK_DAY)
        elif "at" not in data:
            await message.answer(t.ASK_TIME, reply_markup=keyboard([(t.NO_TIME, "notime")]))
        elif "city" not in data:
            if options := data.get("options"):
                await message.answer(
                    t.CHOOSE_CITY,
                    reply_markup=keyboard(
                        *[
                            [(cities.describe(cities.get(i), data["title"])[:60], f"city:{i}")]
                            for i in options
                        ]
                    ),
                )
            else:
                await message.answer(t.ASK_PLACE)
        else:
            birth = birth_from(data)
            note = ""
            if birth["at"]:
                try:
                    _, repeated = to_utc(
                        date.fromisoformat(birth["day"]),
                        time.fromisoformat(birth["at"]),
                        birth["tz"],
                    )
                except NonexistentTime:
                    await state.set_data({k: v for k, v in data.items() if k != "at"})
                    await message.answer(t.NONEXISTENT_TIME)
                    return
                note = t.REPEATED_HOUR if repeated else ""
            await message.answer(
                t.CONFIRM.format(birth=birth_line(birth)) + note,
                reply_markup=keyboard([(t.CONFIRM_YES, "confirm")]),
            )

    def birth_from(data: dict) -> dict:
        city = cities.get(data["city"])
        return {
            "day": data["day"],
            "at": data["at"],
            "place": cities.describe(city, data["title"]),
            "tz": city.tz,
            "lat": city.lat,
            "lng": city.lng,
        }

    async def ask_birth(message: Message, state: FSMContext) -> None:
        await state.set_state(Form.birth)
        await state.set_data({})
        await message.answer(t.ASK_BIRTH)

    # Повідомлення. Криза перевіряється першою, у будь-якому стані.

    @router.message(F.text.func(looks_like_crisis))
    async def crisis(message: Message, state: FSMContext) -> None:
        await state.clear()
        await message.answer(t.CRISIS)

    @router.message(CommandStart())
    async def start(message: Message, state: FSMContext) -> None:
        await state.clear()
        person = message.from_user.id
        if storage.load(person):
            await show_menu(message)
        elif storage.has_agreed(person):
            await ask_birth(message, state)
        else:
            await message.answer(
                t.START.format(ai=t.AI_ON if ai else t.AI_OFF),
                reply_markup=keyboard([(t.CONSENT, "agree")]),
            )

    @router.message(Command("help"))
    async def help_(message: Message) -> None:
        await message.answer(t.HELP)

    @router.message(Command("new"))
    async def new(message: Message, state: FSMContext) -> None:
        if storage.has_agreed(message.from_user.id):
            await ask_birth(message, state)
        else:
            await message.answer(t.NO_PROFILE)

    @router.message(Command("profile", "questions"))
    async def saved(message: Message) -> None:
        record = storage.load(message.from_user.id)
        if not record:
            await message.answer(t.NO_PROFILE)
        elif message.text.startswith("/profile"):
            await show_profile(message, record)
        else:
            await show_spheres(message, record)

    @router.message(Command("delete"))
    async def ask_delete(message: Message) -> None:
        await message.answer(
            t.DELETE, reply_markup=keyboard([(t.DELETE_YES, "wipe"), (t.DELETE_NO, "keep")])
        )

    @router.message(StateFilter(Form.birth), F.text)
    async def birth_text(message: Message, state: FSMContext) -> None:
        try:
            parsed = parse(message.text)
        except BadInput as e:
            await message.answer(t.BAD_INPUT[str(e)])
            return
        data = await state.get_data()
        if parsed.day:
            if not 1900 <= parsed.day.year or parsed.day > date.today():
                await message.answer(t.BAD_YEAR)
                return
            if not is_adult(parsed.day):
                await message.answer(t.TOO_YOUNG)
                return
            data["day"] = parsed.day.isoformat()
        if parsed.at or parsed.no_time:
            data["at"] = parsed.at.strftime("%H:%M") if parsed.at else None
        missing = None
        if parsed.place:
            found = cities.search(parsed.place)
            if found:
                data.pop("city", None)
                data["title"] = " ".join(parsed.place.split(",")[0].split())
                data["options"] = [c.id for c in found]
                if len(found) == 1:
                    data["city"] = found[0].id
            else:
                missing = parsed.place
        await state.set_data(data)
        if missing:
            await message.answer(t.CITY_NOT_FOUND.format(place=escape(missing[:80])))
        else:
            await advance(message, state)

    @router.message(F.text)
    async def outside(message: Message) -> None:
        await message.answer(t.OUTSIDE if storage.load(message.from_user.id) else t.NO_PROFILE)

    @router.message()
    async def not_text(message: Message) -> None:
        await message.answer(t.TEXT_ONLY)

    # Кнопки

    @router.callback_query(F.data == "agree")
    async def agree(query: CallbackQuery, state: FSMContext) -> None:
        await query.answer()
        storage.agree(query.from_user.id)
        await ask_birth(query.message, state)

    @router.callback_query(F.data == "new")
    async def new_button(query: CallbackQuery, state: FSMContext) -> None:
        await query.answer()
        if storage.has_agreed(query.from_user.id):
            await ask_birth(query.message, state)
        else:
            await query.message.answer(t.NO_PROFILE)

    @router.callback_query(StateFilter(Form.birth), F.data == "notime")
    async def no_time(query: CallbackQuery, state: FSMContext) -> None:
        await query.answer()
        await state.update_data(at=None)
        await advance(query.message, state)

    @router.callback_query(StateFilter(Form.birth), F.data.startswith("city:"))
    async def pick_city(query: CallbackQuery, state: FSMContext) -> None:
        await query.answer()
        data = await state.get_data()
        chosen = int(query.data.split(":")[1])
        if chosen in data.get("options", []):
            await state.update_data(city=chosen)
        await advance(query.message, state)

    @router.callback_query(StateFilter(Form.birth), F.data == "confirm")
    async def confirm(query: CallbackQuery, state: FSMContext, bot: Bot) -> None:
        await query.answer()
        person, data = query.from_user.id, await state.get_data()
        if not {"day", "at", "city"} <= data.keys():
            await advance(query.message, state)
            return
        if person in busy:
            await query.message.answer(t.STILL_WORKING)
            return
        busy.add(person)
        try:
            await state.clear()
            await query.message.answer(t.WORKING)
            async with ChatActionSender.typing(bot=bot, chat_id=query.message.chat.id):
                record = await service.create(person, birth_from(data))
        finally:
            busy.discard(person)
        if record:
            await show_profile(query.message, record)
            await show_spheres(query.message, record)

    @router.callback_query(F.data == "wipe")
    async def wipe(query: CallbackQuery, state: FSMContext) -> None:
        await query.answer()
        await state.clear()
        storage.delete(query.from_user.id)
        await query.message.answer(t.DELETED)

    @router.callback_query(F.data == "keep")
    async def keep(query: CallbackQuery) -> None:
        await query.answer()
        await query.message.answer(t.KEPT)

    @router.callback_query(F.data.startswith("hit:"))
    async def feedback(query: CallbackQuery) -> None:
        if storage.has_agreed(query.from_user.id):
            storage.add_feedback(query.from_user.id, query.data == "hit:1")
        await query.answer(t.THANKS)

    @router.callback_query(F.data.regexp(r"^(profile|spheres|(ask|pdf|more):\w+)$"))
    async def with_record(query: CallbackQuery, bot: Bot) -> None:
        person = query.from_user.id
        record = storage.load(person)
        action, _, sphere = query.data.partition(":")
        if not record or (sphere and sphere != "all" and sphere not in SPHERES):
            await query.answer(t.OUTDATED, show_alert=True)
            return
        if action == "more":
            await more(query, bot, record, sphere)
            return
        await query.answer()
        if action == "profile":
            await show_profile(query.message, record)
        elif action == "spheres":
            await show_spheres(query.message, record)
        elif action == "ask":
            await show_questions(query.message, record, sphere)
        else:
            chosen = record["order"] if sphere == "all" else [sphere]
            pdf = questions_pdf(
                f"Ключовий архетип: {record['archetypes'][0]}",
                [(SPHERES[s], record["questions"][s]) for s in chosen],
            )
            await query.message.answer_document(
                BufferedInputFile(pdf, "Питання для саморефлексії.pdf")
            )

    async def more(query: CallbackQuery, bot: Bot, record: dict, sphere: str) -> None:
        person = query.from_user.id
        if person in busy:
            await query.answer(t.STILL_WORKING)
            return
        busy.add(person)
        try:
            await query.answer()
            async with ChatActionSender.typing(bot=bot, chat_id=query.message.chat.id):
                renewed = await service.renew(person, record, sphere)
        finally:
            busy.discard(person)
        if renewed:
            await show_questions(query.message, renewed, sphere)
        else:
            await query.message.answer(t.LIMIT)

    @router.callback_query()
    async def outdated(query: CallbackQuery) -> None:
        await query.answer(t.OUTDATED, show_alert=True)

    @router.error()
    async def failed(event: ErrorEvent) -> None:
        # Без тексту повідомлення: у ньому можуть бути дані народження.
        log.error("Помилка обробки", exc_info=event.exception)
        source = event.update.message or (
            event.update.callback_query and event.update.callback_query.message
        )
        if source:
            await source.answer(t.FAILED)

    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    return dispatcher
