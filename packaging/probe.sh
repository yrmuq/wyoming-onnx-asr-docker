#!/usr/bin/env bash
# Confirm an inference failure only after a successful download and startup.
set -euo pipefail
image=$1
volume=$(docker volume create)
container=
cleanup() {
  if [[ -n $container ]]; then docker rm -f "$container" >/dev/null; fi
  docker volume rm "$volume" >/dev/null
}
trap cleanup EXIT

start() {
  container=$(docker run -d --read-only -v "$volume:/data" "$@" "$image")
  for ((i=0; i<150; i++)); do
    if [[ $(docker inspect -f '{{.State.Running}}' "$container") != true ]]; then
      docker logs "$container"
      return 1
    fi
    if [[ $(docker inspect -f '{{.State.Health.Status}}' "$container") == healthy ]]; then
      return 0
    fi
    sleep 2
  done
  return 1
}
start
docker rm -f "$container" >/dev/null
container=
start --network=none -e OFFLINE=true
docker exec -i "$container" python3 - <<'PY'
import asyncio
from wyoming.asr import Transcribe, Transcript
from wyoming.audio import AudioStart, AudioChunk, AudioStop
from wyoming.client import AsyncTcpClient
from wyoming.error import Error

async def run():
    async with asyncio.timeout(30), AsyncTcpClient("127.0.0.1", 10305) as client:
        for message in (Transcribe(language="ru"), AudioStart(16000, 2, 1),
                        AudioChunk(16000, 2, 1, b"\x01\x00" * 16000), AudioStop()):
            await client.write_event(message.event())
        event = await client.read_event()
        if event and Error.is_type(event.type) and Error.from_event(event).code == "ASR014":
            raise SystemExit(42)
        assert event and Transcript.is_type(event.type)
        assert isinstance(Transcript.from_event(event).text, str)

asyncio.run(run())
PY
