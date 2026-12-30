import asyncio
import hashlib
import io
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from wyoming.asr import Transcribe, Transcript
from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.client import AsyncTcpClient
from wyoming.error import Error
from wyoming.info import Describe, Info
from wyoming.ping import Ping, Pong

from wyoming_asr import DEV, NAME
from wyoming_asr.gigaam import MANIFEST, filenames, obtain
from wyoming_asr.health import ready
from wyoming_asr.server import Service
from wyoming_asr.settings import MODELS, ServiceError, Settings


class StorageTests(unittest.TestCase):
    def test_defaults(self):
        config = Settings.read({})
        self.assertEqual((config.model, config.precision), ("gigaam-v4-ctc", "int8"))
        self.assertEqual(config.data.name, "dev" if DEV else "stable")
        self.assertEqual(NAME.count(" dev"), int(DEV))
        for key, value in (("MODEL", "unknown"), ("THREADS", "0"), ("PORT", "65536"),
                           ("OFFLINE", "nope"), ("QUANTIZATION", "int4"), ("LANGUAGE", "fr")):
            with self.subTest(key=key), self.assertRaises(ServiceError):
                Settings.read({key: value})

    def test_manifest(self):
        names = {name for model in MODELS for q in ("int8", "fp32")
                 for name in filenames(model, q)}
        self.assertEqual(names, MANIFEST["files"].keys())
        self.assertEqual(len(filenames(MODELS[0], "int8")), 3)
        self.assertEqual(len(filenames(MODELS[-1], "int8")), 5)

    @patch("wyoming_asr.gigaam.urlopen")
    def test_download_once_and_verify(self, open_url):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "config.json"
            digest = hashlib.sha256(b"ok").hexdigest()
            with self.assertRaises(ServiceError):
                obtain(target, digest, True)
            open_url.assert_not_called()
            open_url.return_value = io.BytesIO(b"partial")
            with self.assertRaises(ServiceError):
                obtain(target, digest, False)
            self.assertEqual(list(Path(d).iterdir()), [])
            open_url.return_value = io.BytesIO(b"ok")
            obtain(target, digest, False)
            obtain(target, digest, False)
            obtain(target, digest, True)
            target.write_bytes(b"custom file")
            with self.assertRaises(ServiceError):
                obtain(target, digest, False)
            self.assertEqual(target.read_bytes(), b"custom file")
            self.assertEqual(open_url.call_count, 2)


class Engine:
    source = "https://example.org"

    def __init__(self):
        self.started = threading.Event()
        self.resume = threading.Event()
        self.resume.set()

    def recognize(self, audio, language):
        self.started.set()
        if not self.resume.wait(3):
            raise TimeoutError
        return f"{language} {len(audio)}"


class WireTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = Engine()
        settings = Settings.read({"LANGUAGE": "auto"})
        self.service = Service(settings, self.engine)
        server = await asyncio.start_server(self.service.connect, "127.0.0.1", 0)
        self.addAsyncCleanup(server.wait_closed)
        self.addCleanup(server.close)
        self.port = server.sockets[0].getsockname()[1]
        self.settings = replace(settings, port=self.port)

    def client(self):
        return AsyncTcpClient("127.0.0.1", self.port)

    async def exchange(self, client, *messages):
        for message in messages:
            await client.write_event(message.event())
        return await asyncio.wait_for(client.read_event(), 3)

    async def test_info_ping_and_multiple_requests(self):
        self.assertTrue(await ready(self.settings))
        async with self.client() as c:
            info = Info.from_event(await self.exchange(c, Describe()))
            self.assertEqual(info.asr[0].models[0].languages, ["ru", "en"])
            self.assertTrue(info.asr[0].requires_external_vad)
            pong = Pong.from_event(await self.exchange(c, Ping(text="hello")))
            self.assertEqual(pong.text, "hello")
            event = await self.exchange(
                c, Transcribe(language="en-GB"), AudioStart(16000, 2, 1),
                AudioChunk(16000, 2, 1, b"\x01\x00" * 800), AudioStop(),
            )
            self.assertEqual(Transcript.from_event(event).text, "en 1600")
            event = await self.exchange(c, Transcribe(language="ru_RU"),
                                        AudioChunk(16000, 2, 2, b"\x01\x00" * 1600), AudioStop())
            self.assertEqual(Transcript.from_event(event).text, "ru 1600")
            self.assertEqual(Transcript.from_event(await self.exchange(c, AudioStop())).text, "")

    async def test_resample_and_silence(self):
        async with self.client() as c:
            event = await self.exchange(c, AudioChunk(8000, 2, 1, b"\x02\x00" * 800), AudioStop())
            self.assertEqual(Transcript.from_event(event).text, "ru 3198")
            event = await self.exchange(c, AudioChunk(16000, 2, 1, bytes(1600)), AudioStop())
            self.assertEqual(Transcript.from_event(event).text, "")

    async def test_errors(self):
        for msg, code in ((Transcribe(language="xx"), "ASR011"),
                          (Transcribe(name="unknown"), "ASR010"),
                          (AudioChunk(16000, 2, 1, b"x"), "ASR012"),
                          (AudioChunk(16000, 2, 1, bytes(1920002)), "ASR013")):
            async with self.client() as c:
                event = await self.exchange(c, msg)
                self.assertEqual(Error.from_event(event).code, code)
        self.assertTrue(await ready(self.settings))

    async def test_health_during_inference(self):
        self.engine.resume.clear()
        async with self.client() as c:
            job = asyncio.create_task(self.exchange(
                c, AudioChunk(16000, 2, 1, b"\x01\x00" * 1600), AudioStop()))
            try:
                self.assertTrue(await asyncio.to_thread(self.engine.started.wait, 1))
                self.assertTrue(await asyncio.wait_for(ready(self.settings), 1))
            finally:
                self.engine.resume.set()
            self.assertEqual(Transcript.from_event(await job).text, "ru 3200")
