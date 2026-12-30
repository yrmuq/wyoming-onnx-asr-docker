"""Exercise Home Assistant Core's actual Wyoming STT provider on a test service."""

import asyncio
import math
import statistics
import time
import wave
from types import SimpleNamespace

from homeassistant.components import stt
from homeassistant.components.wyoming.data import WyomingService
from homeassistant.components.wyoming.stt import WyomingSttProvider

COMMANDS = (
    "включи свет на кухне", "выключи свет в спальне", "открой шторы",
    "закрой дверь", "какая температура в комнате", "включи ночник",
)


async def chunks(pcm):
    for start in range(0, len(pcm), 1280):
        yield pcm[start:start + 1280]


async def benchmark(port, directory, repeats=5):
    service = await WyomingService.create("127.0.0.1", port)
    assert service and service.has_services()
    provider = WyomingSttProvider(SimpleNamespace(entry_id="test"), service)
    assert "ru" in provider.supported_languages and provider.audio_processing.requires_external_vad
    meta = stt.SpeechMetadata(
        "ru", stt.AudioFormats.WAV, stt.AudioCodecs.PCM, stt.AudioBitRates.BITRATE_16,
        stt.AudioSampleRates.SAMPLERATE_16000, stt.AudioChannels.CHANNEL_MONO,
    )
    audio = []
    for i in range(1, len(COMMANDS) + 1):
        with wave.open(str(directory / f"t{i}.wav"), "rb") as wav:
            assert wav.getparams()[:3] == (1, 2, 16000)
            audio.append(wav.readframes(wav.getnframes()))
    times = []
    correct = 0
    for _ in range(repeats):
        for pcm, expected in zip(audio, COMMANDS, strict=True):
            start = time.perf_counter()
            result = await asyncio.wait_for(provider.async_process_audio_stream(meta, chunks(pcm)), 15)
            times.append(round((time.perf_counter() - start) * 1000, 1))
            assert result.result == stt.SpeechResultState.SUCCESS and result.text
            correct += result.text.lower().rstrip(".?!") == expected
    return dict(correct=correct, count=len(times), first_ms=times[0],
                median_ms=statistics.median(times), p95_ms=sorted(times)[math.ceil(.95 * len(times))-1])
