import os
import shutil

import discord
from discord.voice_state import VoiceConnectionState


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
    return AudioOpus(
        url, before_options='-f lavfi' if tono else None, **FFMPEG_OPTIONS
    )
