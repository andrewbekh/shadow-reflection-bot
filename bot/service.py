"""Від даних народження до профілю й питань. Нічого не знає про Telegram."""

from __future__ import annotations

from collections import Counter
from datetime import date, time

from .ai import Writer
from .archetypes import Place, top_archetypes
from .chart import Chart, birth_chart
from .profile import SPHERES, facts, place_name, ready_profile, ready_questions, sphere_order
from .storage import Storage

NEW_QUESTIONS_A_DAY = 3
AI_CALLS_A_DAY = 6


class Service:
    def __init__(self, storage: Storage, writer: Writer | None, ai_monthly_limit: int):
        self.storage = storage
        self._writer = writer
        self._monthly = ai_monthly_limit
        # Денні лічильники лише в пам'яті: щоб /delete їх не обнуляв і не лишав слідів у базі.
        self._today = date.today()
        self._used: Counter[tuple[str, int]] = Counter()

    def _take(self, what: str, person: int, limit: int) -> bool:
        if self._today != date.today():
            self._today = date.today()
            self._used.clear()
        if self._used[what, person] >= limit:
            return False
        self._used[what, person] += 1
        return True

    def _writer_for(self, person: int) -> Writer | None:
        if not self._writer or not self._take("ai", person, AI_CALLS_A_DAY):
            return None
        return self._writer if self.storage.take_ai_call(self._monthly) else None

    @staticmethod
    def chart(birth: dict) -> Chart:
        return birth_chart(
            date.fromisoformat(birth["day"]),
            time.fromisoformat(birth["at"]) if birth["at"] else None,
            birth["tz"],
            birth["lat"],
            birth["lng"],
        )

    @staticmethod
    def places(chart: Chart) -> list[Place]:
        return top_archetypes(chart)

    async def create(self, person: int, birth: dict) -> dict | None:
        """Новий профіль. None, якщо людина встигла видалити свої дані."""
        chart = self.chart(birth)
        places = self.places(chart)
        writer = self._writer_for(person)
        written = await writer.full(facts(chart, places)) if writer else None
        profile, questions = written or (
            ready_profile(chart, places),
            {s: ready_questions(places, s) for s in SPHERES},
        )
        record = {
            "birth": birth,
            "archetypes": [place_name(p) for p in places],
            "profile": profile,
            "questions": questions,
            "order": sphere_order(chart),
            "seen": {},
            "turns": {},
        }
        return record if self.storage.save(person, record) else None

    async def renew(self, person: int, record: dict, sphere: str) -> dict | None:
        """Нові питання для сфери. None, коли денний ліміт вичерпано."""
        if not self._take("new", person, NEW_QUESTIONS_A_DAY):
            return None
        chart = self.chart(record["birth"])
        places = self.places(chart)
        seen = record["seen"].get(sphere, []) + record["questions"][sphere]
        writer = self._writer_for(person)
        fresh = await writer.more(facts(chart, places), sphere, seen[-24:]) if writer else None
        if not fresh:
            turn = record["turns"].get(sphere, 0)
            fresh = ready_questions(places, sphere, turn)
            if fresh == record["questions"][sphere]:
                turn += 1
                fresh = ready_questions(places, sphere, turn)
            record["turns"][sphere] = turn + 1
        record["seen"][sphere] = seen[-24:]
        record["questions"][sphere] = fresh
        self.storage.save(person, record)
        return record
