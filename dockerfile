FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates ffmpeg libopus0 tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 doombot \
    && useradd --uid 10001 --gid doombot --create-home --shell /usr/sbin/nologin doombot

WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install -r requirements.txt \
    && python -m pip check

COPY doombot.py musica.py reproductor.py voz.py test_doombot.py ./

ENV HOME=/home/doombot
USER doombot

# Verificar dependencias y audio local antes de arrancar el bot.
RUN deno --version \
    && python -c "from deno import find_deno_bin; print(find_deno_bin())" \
    && ffmpeg -hide_banner -loglevel error -f lavfi -i sine=frequency=440:duration=0.1 -c:a libopus -f null - \
    && python -m unittest -q test_doombot

STOPSIGNAL SIGINT
CMD ["python", "-u", "doombot.py"]
