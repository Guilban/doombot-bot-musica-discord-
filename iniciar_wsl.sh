#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
venv="$HOME/.venvs/doombot"
if ! command -v ffmpeg >/dev/null || ! python3 -c 'import venv, ensurepip' 2>/dev/null; then
    sudo apt-get update
    sudo apt-get install -y python3-venv ffmpeg libopus0
fi
if [[ ! -x "$venv/bin/python" ]]; then
    python3 -m venv "$venv"
fi
source "$venv/bin/activate"
if [[ ! -f "$venv/.installed" || requirements.txt -nt "$venv/.installed" ]]; then
    python -m pip install -r requirements.txt
    python -m pip check
    deno --version
    touch "$venv/.installed"
fi
if [[ "${1:-}" == "--check" ]]; then
    python -m pip check
    python -c 'import doombot as d; print(len(d.bot.commands), "comandos"); a=d.fuente_opus("sine=frequency=440:duration=3", tono=True); dec=d.discord.opus.Decoder(); data=b"".join(dec.decode(a.read()) for _ in range(150)); a.cleanup(); assert len(data)==576000 and any(data); print("Opus OK")'
    exit 0
fi
exec 9>"$venv/doombot.lock"
if ! flock -n 9 || pgrep -u "$UID" -fx 'python doombot\.py' >/dev/null; then
    echo "DoomBot ya está en ejecución en Ubuntu. Usa la consola abierta."
    exit 1
fi
exec python doombot.py
