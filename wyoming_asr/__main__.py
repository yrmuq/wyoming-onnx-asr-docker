"""Start listening only after the selected model has passed a warm-up inference."""

import asyncio
import logging
import os
import signal
import sys

from . import NAME, VERSION
from .gigaam import GigaAM
from .server import Service
from .settings import ServiceError, Settings


async def serve(settings: Settings):
    try:
        service = Service(settings, GigaAM(settings))
    except ServiceError:
        raise
    except Exception as exc:
        raise ServiceError("ASR015", "Model initialization failed") from exc
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    try:
        server = await asyncio.start_server(service.connect, "0.0.0.0", settings.port)
    except OSError as exc:
        raise ServiceError("ASR016", "Cannot bind the Wyoming port") from exc
    async with server:
        logging.info("%s %s ready on port %d, %s %s, %d CPU threads",
                     NAME, VERSION, settings.port, settings.model, settings.precision, settings.threads)
        await stop.wait()


def main():
    try:
        settings = Settings.read(os.environ)
        logging.basicConfig(level=settings.log_level, format="%(levelname)s %(message)s")
        asyncio.run(serve(settings))
    except ServiceError as exc:
        logging.error("%s %s", exc.code, exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
