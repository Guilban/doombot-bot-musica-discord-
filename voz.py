import json
import os
import shutil

import discord
from discord.voice_state import VoiceConnectionState


BITRATE_OPUS_KBPS = 128  # Valor predeterminado de discord.py 2.7.1.
FFMPEG_OPTIONS = {'options': '-vn'}
ffmpeg = shutil.which('ffmpeg')
if not ffmpeg and os.name == 'nt':
    from imageio_ffmpeg import get_ffmpeg_exe
    ffmpeg = get_ffmpeg_exe()
FFMPEG_OPTIONS['executable'] = ffmpeg or 'ffmpeg'


class ConexionVoz(VoiceConnectionState):
    enviados = fallidos = 0
    ultimo_error = None

    def send_packet(self, packet):
        try:
            super().send_packet(packet)
        except OSError as error:
            self.fallidos += 1
            self.ultimo_error = error.errno
            if self.fallidos == 1:
                print("Error UDP de voz:", error)
            raise
        self.enviados += 1


class VozDiscord(discord.VoiceClient):
    def create_connection_state(self):
        return ConexionVoz(self)


class AudioOpus(discord.FFmpegOpusAudio):
    def read(self):
        packet = super().read()
        while packet.startswith((b'OpusHead', b'OpusTags')):
            packet = super().read()
        return packet


def fuente_opus(url, *, tono=False):
    # FFmpegOpusAudio usa 48 kHz estéreo y codifica con libopus por defecto.
    diagnostico = {
        "tipo": "tono" if tono else "reproduccion",
        "codec": "libopus",
        "bitrate_objetivo_kbps": BITRATE_OPUS_KBPS,
        "frecuencia_hz": 48000,
        "canales": 2,
        "fec": True,
        "perdida_paquetes_configurada_pct": 15,
    }
    print("AUDIO_SALIDA " + json.dumps(diagnostico), flush=True)
    return AudioOpus(
        url, bitrate=BITRATE_OPUS_KBPS,
        before_options='-f lavfi' if tono else None, **FFMPEG_OPTIONS
    )
