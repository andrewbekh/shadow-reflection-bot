import json

import anthropic
import httpx2
import pytest

from bot.ai import Writer
from bot.profile import SPHERES

FOUR = [f"Питання {i}?" for i in range(4)]
FULL = {"profile": ["Один.", "Два.", "Три."], "questions": dict.fromkeys(SPHERES, FOUR)}


def writer(answer, *, status=200, stop="end_turn", seen=None):
    def respond(request):
        if seen is not None:
            seen.append(json.loads(request.content))
        if status != 200:
            error = {"type": "error", "error": {"type": "api_error", "message": "x"}}
            return httpx2.Response(status, json=error)
        text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
        return httpx2.Response(
            200,
            json={
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": "claude-sonnet-5-6",
                "content": [{"type": "text", "text": text}],
                "stop_reason": stop,
                "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1},
            },
        )

    client = anthropic.AsyncAnthropic(
        api_key="test",
        max_retries=0,
        http_client=anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(respond)),
    )
    return Writer(client, "claude-sonnet-5-6")


async def test_full_text_and_request():
    seen = []
    profile, questions = await writer(FULL, seen=seen).full({"ключовий": "Герой"})
    assert profile == FULL["profile"] and questions["love"] == FOUR
    [body] = seen
    assert body["output_config"]["effort"] == "low"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert not {"thinking", "temperature", "tool_choice"} & body.keys()


@pytest.mark.parametrize(
    "broken",
    [
        {"answer": FULL, "status": 500},
        {"answer": FULL, "status": 429},
        {"answer": FULL, "stop": "refusal"},
        {"answer": FULL, "stop": "max_tokens"},
        {"answer": "{обірвано", "stop": "schema_enforcement_failed"},
        {"answer": {**FULL, "questions": dict.fromkeys(SPHERES, FOUR[:3])}},
        {"answer": {**FULL, "profile": []}},
    ],
)
async def test_unusable_answer_gives_none(broken):
    assert await writer(broken.pop("answer"), **broken).full({}) is None


async def test_more():
    assert await writer({"questions": FOUR}).more({}, "love", []) == FOUR
    assert await writer({"questions": ["Без знака"] * 4}).more({}, "love", []) is None
