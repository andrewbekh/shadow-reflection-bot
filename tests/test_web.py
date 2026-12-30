"""Сайт на localhost. Усі дані народження вигадані."""

import json
import re
import threading
from http.client import HTTPConnection

import pytest

from bot.cities import Cities
from bot.messages import SUPPORT
from bot.profile import texts
from web.__main__ import STATIC, make_server
from web.results import tarot_cards

BIRTH = {"day": "1990-06-15", "at": "14:30", "title": "Київ"}


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    path = tmp_path_factory.mktemp("cities") / "cities.sqlite"
    kyiv = Cities(path).search("Київ")[0].id
    server = make_server(0, path)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def call(method, url, body=None, **headers):
        connection = HTTPConnection("127.0.0.1", server.server_address[1])
        connection.request(method, url, body and json.dumps(body), headers)
        response = connection.getresponse()
        data = response.read()
        connection.close()
        kind = response.getheader("Content-Type", "")
        return response.status, json.loads(data) if "json" in kind else data

    call.kyiv = kyiv
    yield call
    server.shutdown()
    server.server_close()


def test_page_and_places(site):
    assert site("GET", "/")[0] == 200
    assert site("GET", "/fonts/")[0] == 404
    status, places = site("GET", "/api/places?q=%D0%9A%D0%B8%D1%97%D0%B2")
    assert status == 200 and places[0] == {"id": site.kyiv, "label": "Київ, Україна"}


def test_tarot_images(site):
    assert tarot_cards().keys() == texts().keys()
    for card in tarot_cards().values():
        assert site("GET", "/" + card["image"])[1].startswith(b"\xff\xd8")
    assert site("GET", "/tarot/images/../../../pyproject.toml")[0] == 404


def test_support_contacts_match_the_bot():
    page = (STATIC / "index.html").read_text("utf-8")
    for contact in [*re.findall("<b>(.+?)</b>", SUPPORT), "findahelpline.com"]:
        assert contact in page


def test_result_with_time(site):
    status, result = site("POST", "/api/result", BIRTH | {"city": site.kyiv})
    assert status == 200
    assert result["birth"] == "15 червня 1990, 14:30, Київ, Україна"
    assert len(result["archetypes"]) == 3 and result["archetypes"][0]["main"]
    assert len(result["profile"]) == 3
    assert len(result["spheres"]) == 4
    assert all(len(s["sets"]) == 3 and len(s["sets"][0]) == 4 for s in result["spheres"])


def test_result_without_time(site):
    status, result = site("POST", "/api/result", BIRTH | {"at": None, "city": site.kyiv})
    assert status == 200 and not result["hasTime"] and result["start"] is None


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"day": ""}, "day"),
        ({"day": "1890-01-01"}, "day"),
        ({"day": "2999-01-01"}, "day"),
        ({"at": "25:00"}, "at"),
        ({"day": "2003-03-30", "at": "03:30"}, "at"),
        ({"city": None}, "place"),
    ],
)
def test_bad_form(site, change, field):
    status, problem = site("POST", "/api/result", BIRTH | {"city": site.kyiv} | change)
    assert status == 400 and problem["field"] == field


def test_pdf(site):
    sections = [{"name": "Гроші й безпека", "questions": ["Що ти відчуваєш?"]}]
    status, pdf = site("POST", "/api/pdf", {"title": "Архетип", "sections": sections})
    assert status == 200 and pdf.startswith(b"%PDF")
    assert site("POST", "/api/pdf", {"title": "Архетип", "sections": [1]})[0] == 400


def test_crisis(site):
    assert site("POST", "/api/check", {"text": "я не хочу жити"})[1] == {"crisis": True}
    assert site("POST", "/api/check", {"text": "я хочу відпочити"})[1] == {"crisis": False}


def test_other_sites_are_refused(site):
    assert site("GET", "/", Host="evil.example")[0] == 403
    assert site("POST", "/api/check", {"text": "x"}, Origin="https://evil.example")[0] == 403
