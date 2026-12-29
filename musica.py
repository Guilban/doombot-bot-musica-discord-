"""Búsqueda y extracción de música. Las llamadas de red son síncronas."""

import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import spotipy
from spotipy.oauth2 import SpotifyClientCredentials
from yt_dlp import YoutubeDL


@dataclass
class Cancion:
    titulo: str
    consulta: str


def opciones_youtube():
    opciones = {
        # Los enlaces HTTPS directos pueden devolver 403 al abrirlos en FFmpeg.
        "format": (
            "bestaudio[protocol^=m3u8]/best[protocol^=m3u8][height<=360]/"
            "best[protocol^=m3u8]/bestaudio/best"
        ),
        "check_formats": False,
        "noplaylist": True,
        "quiet": True,
    }
    if os.name == "nt" or Path(sys.executable).with_name("deno").exists():
        from deno import find_deno_bin

        opciones["js_runtimes"] = {"deno": {"path": str(find_deno_bin())}}
    return opciones


@contextmanager
def cliente_youtube(opciones):
    """Carga una sesión opcional desde una copia privada de cookies."""
    ruta = os.getenv("DOOMBOT_COOKIE_FILE", "").strip()
    if not ruta:
        print("AUDIO_SESION cookies=desactivadas", flush=True)
        with YoutubeDL(opciones) as ydl:
            yield ydl
        return

    with tempfile.TemporaryDirectory(prefix="doombot-cookies-") as directorio:
        copia = Path(directorio) / "cookies.txt"
        try:
            shutil.copyfile(ruta, copia)
            copia.chmod(0o600)
        except OSError:
            print("AUDIO_SESION cookies=no_disponibles", flush=True)
            raise ValueError("No se pudo leer DOOMBOT_COOKIE_FILE") from None

        # yt-dlp puede actualizar el cookie jar al cerrar. La copia temporal
        # evita modificar el fichero montado y compartir escritura entre tareas.
        print("AUDIO_SESION cookies=configuradas", flush=True)
        with YoutubeDL(dict(opciones, cookiefile=str(copia))) as ydl:
            yield ydl


def canciones_spotify(tipo, identificador):
    cliente = spotipy.Spotify(auth_manager=SpotifyClientCredentials(
        client_id=os.environ["SPOTIFY_CLIENT_ID"],
        client_secret=os.environ["SPOTIFY_CLIENT_SECRET"],
    ))
    if tipo == "track":
        pagina = {"items": [cliente.track(identificador)]}
    else:
        lista = cliente.playlist(identificador)
        pagina = lista.get("tracks") or lista["items"]

    while pagina:
        for item in pagina["items"]:
            pista = item.get("track", item.get("item", item))
            if pista and pista.get("artists"):
                titulo = f"{pista['name']} - {pista['artists'][0]['name']}"
                yield Cancion(titulo, f"ytsearch1:{titulo}")
        pagina = cliente.next(pagina) if pagina.get("next") else None


def preparar(consulta):
    consulta = consulta.strip().strip("<>")
    spotify = re.match(r"https?://open\.spotify\.com/(?:intl-[\w-]+/)?(track|playlist)/(\w+)", consulta)
    if spotify:
        return list(canciones_spotify(*spotify.groups()))

    if not re.match(r"^(?:https?://)?(?:(?:www|music|m)\.)?(?:youtube\.com|youtu\.be)/", consulta):
        return [Cancion(consulta, f"ytsearch1:{consulta}")]

    url = consulta if "://" in consulta else "https://" + consulta
    listas = parse_qs(urlsplit(url).query).get("list")
    if not listas:
        return [Cancion(url, url)]

    opciones = dict(opciones_youtube(), extract_flat=True, noplaylist=False)
    with cliente_youtube(opciones) as ydl:
        datos = ydl.extract_info(f"https://www.youtube.com/playlist?list={listas[0]}", download=False)
        return [
            Cancion(item.get("title") or item["id"], f"https://www.youtube.com/watch?v={item['id']}")
            for item in datos["entries"] if item and item.get("id")
        ]


def registrar_audio_origen(datos):
    """Registra metadatos disponibles, sin URLs, títulos ni cabeceras."""
    campos = {
        "formato": "format_id",
        "protocolo": "protocol",
        "contenedor": "ext",
        "codec_audio": "acodec",
        "codec_video": "vcodec",
        "bitrate_audio_kbps": "abr",
        "bitrate_total_kbps": "tbr",
        "frecuencia_hz": "asr",
        "canales": "audio_channels",
    }
    diagnostico = {nombre: datos.get(clave) for nombre, clave in campos.items()}
    print("AUDIO_ORIGEN " + json.dumps(diagnostico, ensure_ascii=True), flush=True)


def extraer_audio(cancion):
    """Resuelve el enlace temporal solamente cuando llega el turno de la canción."""
    opciones = opciones_youtube()
    opciones["extractor_args"] = {"youtube": {"player_client": ["web_embedded", "default"]}}
    with cliente_youtube(opciones) as ydl:
        datos = ydl.extract_info(cancion.consulta, download=False)
        if "entries" in datos:
            datos = next((item for item in datos["entries"] if item), None)
        if not datos or not datos.get("url"):
            raise ValueError("Sin resultados de audio")
        registrar_audio_origen(datos)
        return datos.get("title") or cancion.titulo, datos["url"]
