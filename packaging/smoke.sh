#!/usr/bin/env bash
set -euo pipefail
image=$1
docker image inspect -f 'Size {{.Size}} bytes' "$image"
docker run --network=none --read-only --tmpfs /tmp --rm --entrypoint python3 \
  -v "$PWD/tests:/tests:ro" "$image" -m unittest discover -s /tests
if [[ ${MODE:-} == dev || ${MODE:-} == stable ]]; then
  title=$(docker inspect -f '{{index .Config.Labels "org.opencontainers.image.title"}}' "$image")
  docker run --rm --network=none --read-only --entrypoint python3 "$image" \
    -c 'from wyoming_asr import DEV, NAME, VERSION
import os, sys
assert os.getuid() != 0
assert os.environ["ORT_DISABLE_TELEMETRY"] == "1"
assert VERSION == sys.argv[1]
assert DEV == (sys.argv[2] == "dev") == sys.argv[3].endswith(" dev") == NAME.endswith(" dev")' \
    "${VERSION#v}" "$MODE" "$title"
fi
bash packaging/probe.sh "$image"
