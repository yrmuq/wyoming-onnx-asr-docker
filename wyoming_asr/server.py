"""A separate Wyoming stream for each client and one shared recognizer."""

import asyncio
import contextlib
import logging
import time
from typing import Protocol

from wyoming.asr import Transcribe, Transcript
from wyoming.audio import AudioChunk, AudioChunkConverter, AudioStart, AudioStop
from wyoming.error import Error
from wyoming.event import Event, async_read_event, async_write_event
from wyoming.info import AsrModel, AsrProgram, Attribution, Describe, Info
from wyoming.ping import Ping, Pong

from . import NAME, VERSION
from .settings import ServiceError, Settings

_LOG = logging.getLogger(__name__)
MAX_AUDIO_BYTES = 60 * 16000 * 2


class Recognizer(Protocol):
    source: str

    def recognize(self, audio: bytearray, language: str) -> str: ...


class BoundedReader:
    """Limit individual binary fields before Wyoming allocates their full size."""

    def __init__(self, reader: asyncio.StreamReader):
        self.readline = reader.readline
        self.reader = reader

    async def readexactly(self, size: int) -> bytes:
        if type(size) is not int or size > 8 * 1024 * 1024:
            raise ServiceError("ASR007", "Wyoming field exceeds 8 MiB")
        return await self.reader.readexactly(size)


class Service:
    def __init__(self, settings: Settings, engine: Recognizer):
        self.settings = settings
        self.engine = engine
        self.lock = asyncio.Lock()
        self.slots = asyncio.Semaphore(16)
        model = AsrModel(
            name=settings.model, languages=list(settings.languages),
            attribution=Attribution(name="GigaAM v4 ONNX", url=engine.source),
            installed=True, description=settings.precision, version=settings.precision,
        )
        self.info = Info(asr=[AsrProgram(
            name=NAME, description="Local speech recognition", installed=True,
            version=VERSION, models=[model], requires_external_vad=True,
            attribution=Attribution(name="yrmuq", url="https://github.com/yrmuq/wyoming-onnx-asr-docker"),
        )]).event()

    async def connect(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            if self.slots.locked():
                raise ServiceError("ASR008", "Too many connections")
            async with self.slots:
                await Session(self).run(BoundedReader(reader), writer)
        except (ConnectionError, TimeoutError):
            pass
        except ServiceError as exc:
            _LOG.warning("%s %s", exc.code, exc)
            with contextlib.suppress(ConnectionError):
                await async_write_event(Error(text=str(exc), code=exc.code).event(), writer)
        finally:
            writer.close()
            with contextlib.suppress(ConnectionError):
                await writer.wait_closed()


class Session:
    def __init__(self, service: Service):
        self.service = service
        self.reset()

    def reset(self):
        self.audio = bytearray()
        self.converter = AudioChunkConverter(rate=16000, width=2, channels=1)
        self.language = self.service.settings.languages[0]

    async def run(self, reader: BoundedReader, writer: asyncio.StreamWriter):
        while True:
            try:
                event = await asyncio.wait_for(async_read_event(reader), timeout=60)
                if event is None:
                    return
                result = await self.handle(event)
            except (KeyError, AttributeError, ValueError, TypeError, OverflowError) as exc:
                raise ServiceError("ASR009", "Malformed Wyoming event") from exc
            if result is not None:
                await asyncio.wait_for(async_write_event(result, writer), timeout=5)

    async def handle(self, event: Event) -> Event | None:
        if Describe.is_type(event.type):
            return self.service.info
        if Ping.is_type(event.type):
            return Pong(text=Ping.from_event(event).text).event()
        if Transcribe.is_type(event.type):
            self.reset()
            request = Transcribe.from_event(event)
            if request.name and request.name != self.service.settings.model:
                raise ServiceError("ASR010", "Requested model is not loaded")
            if request.language:
                self.language = request.language.lower().replace("_", "-").split("-")[0]
                if self.language not in self.service.settings.languages:
                    raise ServiceError("ASR011", "Language not enabled")
        elif AudioStart.is_type(event.type):
            self.audio.clear()
            self.converter = AudioChunkConverter(rate=16000, width=2, channels=1)
        elif AudioChunk.is_type(event.type):
            chunk = AudioChunk.from_event(event)
            if not (8000 <= chunk.rate <= 192000 and chunk.channels in (1, 2)
                    and chunk.width in (1, 2, 3, 4)
                    and len(chunk.audio) % (chunk.width * chunk.channels) == 0):
                raise ServiceError("ASR012", "Invalid PCM audio format or length")
            pcm = self.converter.convert(chunk).audio
            if len(self.audio) + len(pcm) > MAX_AUDIO_BYTES:
                raise ServiceError("ASR013", "Command exceeds 60 seconds")
            self.audio.extend(pcm)
        elif AudioStop.is_type(event.type):
            audio, language = self.audio, self.language
            self.reset()
            text = ""
            if audio and audio.count(0) != len(audio):
                start = time.monotonic()
                try:
                    async with self.service.lock:
                        text = await asyncio.to_thread(self.service.engine.recognize, audio, language)
                except Exception as exc:
                    raise ServiceError("ASR014", "Recognition failed") from exc
                _LOG.debug("Audio %.2f s, response %.0f ms", len(audio) / 32000,
                           (time.monotonic() - start) * 1000)
            return Transcript(text=text, language=language).event()
        return None
