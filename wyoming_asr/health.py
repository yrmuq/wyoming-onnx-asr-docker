"""Query the live service without importing NumPy or loading a second model."""

import asyncio
import os
import sys

from wyoming.client import AsyncTcpClient
from wyoming.info import Describe, Info

from . import NAME, VERSION
from .settings import Settings


async def ready(settings: Settings) -> bool:
    async with asyncio.timeout(3), AsyncTcpClient("127.0.0.1", settings.port) as client:
        await client.write_event(Describe().event())
        reply = await client.read_event()
        if reply is None or not Info.is_type(reply.type):
            return False
        return any(
            program.name == NAME and program.version == VERSION and program.installed
            and any(model.installed and model.name == settings.model for model in program.models)
            for program in Info.from_event(reply).asr
        )


if __name__ == "__main__":
    try:
        healthy = asyncio.run(ready(Settings.read(os.environ)))
    except (OSError, ValueError, KeyError):
        healthy = False
    sys.exit(0 if healthy else "ASR017 Wyoming service is not ready")
