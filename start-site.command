#!/bin/bash
# Запускає сайт на цьому комп'ютері. У Finder досить двічі клацнути цей файл.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

if command -v uv >/dev/null; then
  exec uv run --no-dev python -m web "$@"
fi

for python in python3.14 python3.13 python3.12 python3; do
  if command -v "$python" >/dev/null &&
    "$python" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
    [ -x .venv/bin/python ] || "$python" -m venv .venv || exit 1
    .venv/bin/python -m pip install --quiet --disable-pip-version-check -e . || exit 1
    exec .venv/bin/python -m web "$@"
  fi
done

echo "Потрібен Python 3.12 або новіший. Встанови його з https://www.python.org/downloads/ і запусти файл ще раз."
exit 1
