"""Профіль і питання від Claude. Архетипи й показники рахує код, модель лише пише."""

from __future__ import annotations

import json
import logging

import anthropic
from pydantic import BaseModel, ValidationError

from .profile import SPHERES

log = logging.getLogger(__name__)

SYSTEM = """\
Ти пишеш українською тексти для бота саморефлексії. Він поєднує коучинг, архетипи Юнга й \
астрологію. Людина читає короткий профіль, а потім відповідає на питання наодинці із собою.

Архетипи, їхні тіні й показники карти вже пораховані й надані тобі. Не змінюй їх і не додавай \
планет, знаків, домів чи аспектів, яких немає в даних.

Профіль: 3-4 абзаци, разом 130-200 слів.
1. Ключовий архетип: у чому його сила і які показники карти на нього вказують.
2. Два додаткові архетипи: як вони доповнюють ключовий або сперечаються з ним.
3. Тінь ключового архетипу разом із показниками фігури «Тінь»: що може бути витіснене і як це \
проявляється у звичайному житті.
Якщо в ключовому місці два архетипи, вони рівноправні, опиши обидва. Якщо час народження \
невідомий, не згадуй доми, Асцендент і MC.

Питання: рівно 4 на кожну потрібну сферу, саме в такому порядку:
1. конкретна недавня ситуація, де могла проявитися тінь;
2. що людина відчуває в такій ситуації;
3. що вона приховує від себе чи інших;
4. маленький крок, який вона обирає сама.
Кожне питання відкрите, коротке (до 20 слів) і про щось конкретне. Воно спирається на тінь, \
архетипи та фігури, але без астрологічних термінів. Не звинувачуй і не стверджуй, що людина щось \
робить чи відчуває. Не давай порад.

Мова:
- на «ти», тепло, просто й точно, без пафосу та кліше;
- нейтрально до статі: без форм на кшталт «ти зробив», «ти готова», «сам», «сама»;
- архетип є гіпотезою: «карта натякає», «можливо», «перевір, чи відгукується». Ніколи не пиши \
«ти є» чи «ти завжди»;
- без діагнозів, прогнозів, медичних тверджень, Markdown, емодзі й довгих тире.

Приклад добрих питань для сфери «Стосунки та любов»:
У якій недавній розмові прозвучало «все нормально», хоча нормально не було?
Що ти відчуваєш, коли близька людина не помічає важливого для тебе?
Яке бажання уваги тобі ніяково визнати перед близькими?
Про що ти попросиш прямо, без натяку, найближчими днями?
"""


class Questions(BaseModel):
    purpose: list[str]
    love: list[str]
    money: list[str]
    work: list[str]


class FullText(BaseModel):
    profile: list[str]
    questions: Questions


class SphereQuestions(BaseModel):
    questions: list[str]


def _four(questions: list[str]) -> list[str]:
    cleaned = [q.strip() for q in questions]
    if len(cleaned) != 4 or not all(q.endswith("?") and len(q) < 300 for q in cleaned):
        raise ValueError("wrong questions")
    return cleaned


class Writer:
    def __init__(self, client: anthropic.AsyncAnthropic, model: str):
        self._client = client
        self._model = model

    async def _ask[T: BaseModel](self, shape: type[T], request: dict) -> T | None:
        try:
            reply = await self._client.messages.parse(
                model=self._model,
                max_tokens=16000,
                system=SYSTEM,
                messages=[{"role": "user", "content": json.dumps(request, ensure_ascii=False)}],
                output_config={"effort": "low"},
                output_format=shape,
            )
        except anthropic.APIStatusError as e:
            log.warning("Claude: HTTP %s, request %s", e.status_code, e.request_id)
        except anthropic.APIConnectionError as e:
            log.warning("Claude: %s", type(e).__name__)
        except (ValidationError, ValueError):
            log.warning("Claude: відповідь не відповідає схемі")
        else:
            if reply.stop_reason == "end_turn" and reply.parsed_output:
                return reply.parsed_output
            log.warning("Claude: stop_reason %s", reply.stop_reason)
        return None

    async def full(self, facts: dict) -> tuple[list[str], dict[str, list[str]]] | None:
        text = await self._ask(
            FullText, {"завдання": "профіль і питання для всіх сфер", "сфери": SPHERES, **facts}
        )
        if not text:
            return None
        try:
            profile = [p.strip() for p in text.profile if p.strip()]
            if not 2 <= len(profile) <= 5 or sum(map(len, profile)) > 3500:
                raise ValueError("wrong profile")
            return profile, {s: _four(getattr(text.questions, s)) for s in SPHERES}
        except ValueError as e:
            log.warning("Claude: %s", e)
            return None

    async def more(self, facts: dict, sphere: str, seen: list[str]) -> list[str] | None:
        text = await self._ask(
            SphereQuestions,
            {
                "завдання": "4 нові питання для однієї сфери, не схожі на вже показані",
                "сфера": SPHERES[sphere],
                "вже показані": seen,
                **facts,
            },
        )
        try:
            return _four(text.questions) if text else None
        except ValueError as e:
            log.warning("Claude: %s", e)
            return None
