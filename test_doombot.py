import asyncio
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import doombot
from musica import Cancion, cliente_youtube, extraer_audio, preparar
from reproductor import Reproductor
from voz import fuente_opus


class MusicaTests(unittest.TestCase):
    @patch("musica.YoutubeDL")
    def test_busqueda_sin_verificacion(self, cliente):
        ydl = cliente.return_value.__enter__.return_value
        ydl.extract_info.return_value = {"entries": [{"title": "Tema", "url": "audio"}]}
        self.assertEqual(extraer_audio(preparar("tema")[0]), ("Tema", "audio"))
        ydl.extract_info.assert_called_once_with("ytsearch1:tema", download=False)
        self.assertFalse(cliente.call_args.args[0]["check_formats"])

    @patch("musica.YoutubeDL")
    def test_playlist_sin_descargar_audio(self, cliente):
        ydl = cliente.return_value.__enter__.return_value
        ydl.extract_info.return_value = {"entries": [{"id": "123", "title": "A"}, None]}
        canciones = preparar("https://youtube.com/watch?v=123&list=abc")
        self.assertEqual(canciones, [Cancion("A", "https://www.youtube.com/watch?v=123")])
        self.assertTrue(cliente.call_args.args[0]["extract_flat"])

    @patch("musica.spotipy.Spotify")
    @patch.dict("os.environ", SPOTIFY_CLIENT_ID="test", SPOTIFY_CLIENT_SECRET="test")
    def test_spotify(self, cliente):
        cliente.return_value.track.return_value = {"name": "A", "artists": [{"name": "B"}]}
        self.assertEqual(preparar("https://open.spotify.com/track/abc")[0].consulta, "ytsearch1:A - B")


class CookiesTests(unittest.TestCase):
    @patch("musica.YoutubeDL")
    @patch.dict("os.environ", DOOMBOT_COOKIE_FILE="")
    def test_sin_cookies(self, cliente):
        with cliente_youtube({"quiet": True}):
            self.assertNotIn("cookiefile", cliente.call_args.args[0])

    @patch("musica.YoutubeDL")
    def test_copia_privada_y_eliminacion(self, cliente):
        with tempfile.TemporaryDirectory() as directorio:
            origen = Path(directorio) / "cookies.txt"
            original = "# Netscape HTTP Cookie File\n"
            origen.write_text(original, encoding="utf-8")
            with patch.dict("os.environ", DOOMBOT_COOKIE_FILE=str(origen)):
                with cliente_youtube({"quiet": True}):
                    copia = Path(cliente.call_args.args[0]["cookiefile"])
                    self.assertNotEqual(copia, origen)
                    self.assertEqual(copia.read_text(encoding="utf-8"), original)
                    copia.write_text("actualizado", encoding="utf-8")
                self.assertFalse(copia.exists())
            self.assertEqual(origen.read_text(encoding="utf-8"), original)

    @patch("musica.YoutubeDL")
    def test_archivo_faltante(self, cliente):
        with tempfile.TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "no-existe.txt"
            with patch.dict("os.environ", DOOMBOT_COOKIE_FILE=str(ruta)):
                with self.assertRaisesRegex(ValueError, "DOOMBOT_COOKIE_FILE"):
                    with cliente_youtube({}):
                        pass
        cliente.assert_not_called()

    @patch("musica.YoutubeDL")
    def test_sesion_en_playlist_y_audio(self, cliente):
        with tempfile.TemporaryDirectory() as directorio:
            origen = Path(directorio) / "cookies.txt"
            origen.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
            ydl = cliente.return_value.__enter__.return_value
            with patch.dict("os.environ", DOOMBOT_COOKIE_FILE=str(origen)):
                ydl.extract_info.return_value = {"entries": [{"id": "test"}]}
                canciones = preparar("https://youtube.com/playlist?list=test")
                ydl.extract_info.return_value = {"title": "Prueba", "url": "audio"}
                self.assertEqual(extraer_audio(canciones[0]), ("Prueba", "audio"))
            self.assertEqual(cliente.call_count, 2)
            for llamada in cliente.call_args_list:
                self.assertIn("cookiefile", llamada.args[0])
                self.assertFalse(Path(llamada.args[0]["cookiefile"]).exists())


class DiagnosticoAudioTests(unittest.TestCase):
    @patch("musica.YoutubeDL")
    def test_registra_metadatos_sin_enlace_ni_titulo(self, cliente):
        ydl = cliente.return_value.__enter__.return_value
        ydl.extract_info.return_value = {
            "entries": [{
                "title": "Grabación de prueba propia",
                "url": "https://example.invalid/audio?token=privado",
                "format_id": "test-format",
                "protocol": "https",
                "ext": "webm",
                "acodec": "opus",
                "vcodec": "none",
                "abr": 96,
                "tbr": 100,
                "asr": 48000,
                "audio_channels": 2,
            }]
        }
        salida = io.StringIO()
        with redirect_stdout(salida):
            titulo, url = extraer_audio(preparar("prueba")[0])
        log = salida.getvalue()
        self.assertEqual(titulo, "Grabación de prueba propia")
        self.assertTrue(url.endswith("token=privado"))
        self.assertNotIn("privado", log)
        self.assertNotIn(titulo, log)
        linea = next(linea for linea in log.splitlines() if linea.startswith("AUDIO_ORIGEN "))
        datos = json.loads(linea.removeprefix("AUDIO_ORIGEN "))
        self.assertEqual(datos["codec_audio"], "opus")
        self.assertEqual(datos["bitrate_audio_kbps"], 96)
        self.assertEqual(datos["bitrate_total_kbps"], 100)
        self.assertEqual(datos["frecuencia_hz"], 48000)
        self.assertEqual(datos["canales"], 2)

    @patch("voz.AudioOpus")
    def test_salida_tono_con_misma_configuracion(self, audio):
        salida = io.StringIO()
        with redirect_stdout(salida):
            self.assertIs(fuente_opus("sine=frequency=440:duration=1", tono=True), audio.return_value)
        datos = json.loads(salida.getvalue().removeprefix("AUDIO_SALIDA "))
        self.assertEqual(datos["tipo"], "tono")
        self.assertEqual(datos["bitrate_objetivo_kbps"], 128)
        self.assertEqual(datos["frecuencia_hz"], 48000)
        self.assertEqual(datos["canales"], 2)
        self.assertEqual(audio.call_args.kwargs["before_options"], "-f lavfi")
        self.assertEqual(audio.call_args.kwargs["bitrate"], 128)
        self.assertEqual(audio.call_args.kwargs["options"], "-vn")


class ColaTests(unittest.IsolatedAsyncioTestCase):
    @patch("reproductor.fuente_opus", side_effect=lambda url: url)
    @patch("reproductor.extraer_audio", side_effect=lambda c: (c.titulo, c.titulo))
    async def test_precarga_al_agregar_y_cambiar_cola(self, extraer, fuente):
        ctx = SimpleNamespace(guild=SimpleNamespace(id=42), send=AsyncMock())
        player = doombot.reproductor(ctx)
        voz = Mock()
        inicio = asyncio.Event()
        voz.play.side_effect = lambda source, after: inicio.set()
        self.addCleanup(player.detener, voz)
        player.agregar(preparar("a"), voz, ctx)
        await asyncio.wait_for(inicio.wait(), 2)
        inicio.clear()
        player.agregar(preparar("b") + preparar("c"), voz, ctx)
        await asyncio.wait_for(player._precarga, 2)
        self.assertEqual(extraer.call_count, 2)
        self.assertEqual(voz.play.call_count, 1)
        await doombot.remove(ctx, 2)
        await asyncio.wait_for(player._precarga, 2)
        ctx.voice_client = voz
        voz.stop.side_effect = lambda: voz.play.call_args.kwargs["after"](None)
        await doombot.skip(ctx)
        await asyncio.wait_for(inicio.wait(), 2)
        self.assertEqual(voz.play.call_args.args[0], "c")
        self.assertEqual(extraer.call_count, 3)
        player.agregar(preparar("d"), voz, ctx)
        await doombot.clear(ctx)
        self.assertIsNone(player._precarga)
        voz.stop.side_effect = None
        player.detener(voz)

    @patch("reproductor.extraer_audio", side_effect=[ValueError(), ("b", "url")])
    async def test_reintenta_si_falla_la_precarga(self, extraer):
        player = Reproductor()
        player.cola = preparar("a") + preparar("b")
        player._sonando = True
        player.actualizar_precarga()
        with self.assertLogs(level="WARNING"):
            resultado = await player._resolver(player.cola[1])
        self.assertEqual(resultado, ("b", "url"))
        self.assertEqual(extraer.call_count, 2)

    async def test_remove_y_clear(self):
        ctx = SimpleNamespace(guild=SimpleNamespace(id=1), send=AsyncMock())
        player = doombot.reproductor(ctx)
        player.cola = [Cancion(t, t) for t in "ABC"]
        await doombot.remove(ctx, 2)
        self.assertEqual([c.titulo for c in player.cola], ["A", "C"])
        await doombot.clear(ctx)
        self.assertEqual(len(player.cola), 1)

    @patch("reproductor.fuente_opus")
    @patch("reproductor.extraer_audio", return_value=("Tema", "audio"))
    async def test_secuencia_y_cancelacion(self, extraer, fuente):
        player, voz, canal = Reproductor(), Mock(), AsyncMock()
        inicio = asyncio.Event()
        finales = []

        def play(source, after):
            finales.append(after)
            inicio.set()

        voz.play.side_effect = play
        player.agregar(preparar("a") + preparar("b"), voz, canal)
        await asyncio.wait_for(inicio.wait(), 2)
        inicio.clear()
        self.assertIsNotNone(player._precarga)
        await asyncio.to_thread(finales[0], None)
        await asyncio.wait_for(inicio.wait(), 2)
        self.assertEqual(len(player.cola), 1)
        player.detener(voz)
        finales[1](None)
        await asyncio.sleep(0)
        self.assertFalse(player.cola)
        self.assertEqual(extraer.call_count, 2)
