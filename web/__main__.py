"""Сайт на цьому комп'ютері: python -m web

Токен Telegram і ключ ШІ не потрібні. Сервер слухає лише 127.0.0.1 і не зберігає
ні даних народження, ні відповідей: вони лишаються у браузері.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from bot.archetypes import load_baseline
from bot.cities import Cities
from bot.pdf import questions_pdf
from bot.safety import looks_like_crisis

from .results import TAROT, FormError, build_result, find_places, tarot_cards

STATIC = Path(__file__).parent / "static"
CITIES = Path(os.getenv("DATA_DIR", "").strip() or "var") / "cities.sqlite"
MAX_BODY = 200_000
log = logging.getLogger("web")


def _is_text(value: object, limit: int) -> bool:
    return isinstance(value, str) and len(value) <= limit


def _pdf(body: dict) -> bytes:
    title, sections = body.get("title"), body.get("sections")
    if not _is_text(title, 300) or not isinstance(sections, list):
        raise ValueError
    clean = []
    for section in sections[:10]:
        name, questions = section["name"], section["questions"]
        if not _is_text(name, 100) or not all(_is_text(q, 500) for q in questions[:20]):
            raise ValueError
        clean.append((name, questions[:20]))
    return questions_pdf(title, clean)


class Handler(SimpleHTTPRequestHandler):
    extensions_map = SimpleHTTPRequestHandler.extensions_map | {
        ".woff2": "font/woff2",
        ".webp": "image/webp",
    }

    def __init__(self, *args, cities: Path, **kwargs):
        self._cities = cities
        super().__init__(*args, directory=str(STATIC), **kwargs)

    def log_message(self, *args) -> None:
        """Адреси запитів містять місце народження, тому в журнал не йдуть."""

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'",
        )
        super().end_headers()

    def _send(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: object) -> None:
        body = json.dumps(data, ensure_ascii=False).encode()
        self._send(status, body, "application/json; charset=utf-8")

    def _is_local(self) -> bool:
        """Чужий сайт не може звертатися сюди через підміну адреси чи запит між сайтами."""
        port = self.server.server_address[1]
        hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") in hosts and (
            origin is None or origin in {f"http://{h}" for h in hosts}
        ):
            return True
        self._json(403, {"error": "Сайт відкривається лише з цього комп'ютера."})
        return False

    def translate_path(self, path: str) -> str:
        """Картинки карт лежать у data/tarot, решта сторінки у web/static."""
        self.directory = str(STATIC)
        if path.startswith("/tarot/images/"):
            self.directory, path = str(TAROT), path.removeprefix("/tarot")
        return super().translate_path(path)

    def list_directory(self, path):
        self.send_error(404)

    def do_HEAD(self) -> None:
        if self._is_local():
            super().do_HEAD()

    def do_GET(self) -> None:
        if not self._is_local():
            return
        url = urlsplit(self.path)
        if url.path != "/api/places":
            super().do_GET()
            return
        query = parse_qs(url.query).get("q", [""])[0][:100]
        self._json(200, find_places(Cities(self._cities), query) if query.strip() else [])

    def do_POST(self) -> None:
        if not self._is_local():
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= MAX_BODY:
                raise ValueError
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError
            if self.path == "/api/result":
                self._json(200, build_result(Cities(self._cities), body))
            elif self.path == "/api/pdf":
                self._send(200, _pdf(body), "application/pdf")
            elif self.path == "/api/check":
                self._json(200, {"crisis": looks_like_crisis(str(body.get("text", "")))})
            else:
                self._json(404, {"error": "Немає такої сторінки."})
        except FormError as e:
            self._json(400, {"error": str(e), "field": e.field})
        except (ValueError, KeyError, TypeError):
            self._json(400, {"error": "Не вдалося прочитати запит."})
        except Exception:
            log.exception("Помилка під час %s", self.path)
            self._json(500, {"error": "Щось пішло не так. Спробуй ще раз."})


def make_server(port: int, cities: Path, tries: int = 1) -> ThreadingHTTPServer:
    """Сервер на першому вільному порту, починаючи з port."""
    for number in range(port, port + tries):
        try:
            return ThreadingHTTPServer(("127.0.0.1", number), partial(Handler, cities=cities))
        except OSError:
            if number == port + tries - 1:
                raise
    raise AssertionError


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m web", description="Сайт на localhost")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true", help="не відкривати браузер")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    # Kerykeion пише в журнал широту місця народження, коли воно за полярним колом.
    logging.getLogger("kerykeion").setLevel(logging.ERROR)
    load_baseline()
    tarot_cards()
    if not CITIES.exists():
        print("Готую список міст, це лише першого разу…", flush=True)
    Cities(CITIES)
    server = make_server(args.port, CITIES, tries=20)
    url = f"http://localhost:{server.server_address[1]}"
    print(f"Сайт працює: {url}\nЩоб зупинити, натисни Ctrl+C.", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСайт зупинено.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
