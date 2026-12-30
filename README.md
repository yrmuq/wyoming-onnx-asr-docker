<div align="center">

# Wyoming ONNX ASR

[![Build](https://github.com/yrmuq/wyoming-onnx-asr-docker/actions/workflows/dev.yml/badge.svg?branch=dev)](https://github.com/yrmuq/wyoming-onnx-asr-docker/actions/workflows/dev.yml)
[![License](https://img.shields.io/badge/license-GPL--3.0--only-blue)](LICENSE)

</div>

---

> [!NOTE]
> The first stable release is pending. The default Compose example will work after that release.

---

Wyoming ONNX ASR transcribes short voice commands for [Home Assistant Assist](https://www.home-assistant.io/voice_control/). It runs GigaAM v4 locally on a CPU using `onnx-asr`. One warmed model serves all clients, so adding a voice satellite does not load another copy.

[Настройка на русском языке](docs/ru.md) · [CPU measurements](docs/performance.md)

---

## Features

- Russian and English input through the [Wyoming Protocol integration](https://www.home-assistant.io/integrations/wyoming/).
- Four GigaAM v4 variants with a choice of INT8 or FP32. Change the model by recreating the container.
- Local audio processing without telemetry. Audio and transcripts stay out of service logs, including debug logs.
- Verified model downloads, persistent storage and offline restarts.
- The container reports healthy when the model has completed warm-up and the live service advertises it to Wyoming clients.

---

<details>
<summary><h2>Configuration</h2></summary>

Edit the service environment in [docker-compose.yml](docker-compose.yml).

| Input | Action |
| --- | --- |
| `MODEL` | Select one model from the table below. Default is `gigaam-v4-ctc`. |
| `QUANTIZATION` | Use `int8` by default. Choose `fp32` to try full precision with more memory and disk space. |
| `THREADS` | CPU threads per inference, from 1 to 256. Start with `2` on a shared host. |
| `LANGUAGE` | Advertise `ru` by default, `en` for English or `auto` for both. |
| `LOG_LEVEL` | Choose `debug`, `info` (default), `warning` or `error`. Debug includes request timings. |
| `OFFLINE` | Default `false` lets the service fetch missing model files. Set `true` after the first successful startup to forbid downloads. |
| `PORT` | Listen on TCP port `10305` by default. Usually only the host side of the Compose port mapping needs changing. |
| `DATA_DIR` | Store the model cache under `/data` by default. Mount the selected directory on persistent storage. |

GigaAM v4 recognizes both languages automatically. The language setting controls what Home Assistant can request. Regional codes such as `ru-RU` map to their base language. Reload the Wyoming integration after changing the advertised languages.

| Model | Output |
| --- | --- |
| `gigaam-v4-ctc` | Plain text for short commands |
| `gigaam-v4-e2e-ctc` | CTC with capitalization, punctuation and normalization |
| `gigaam-v4-rnnt` | Plain text with the RNN-T decoder |
| `gigaam-v4-e2e-rnnt` | RNN-T with capitalization, punctuation and normalization |

Home Assistant detects the end of each command. The service returns a single transcript after receiving the complete utterance. It accepts up to 60 seconds per utterance and processes requests one at a time. Clients can connect concurrently.

</details>

---

## Installation & Usage

### Architecture & Format Support

| Architecture | Status |
| --- | --- |
| Linux x86_64 | ✅ Test image available |
| Linux arm64 | ❌ Pending native release checks |

### Release Scheme

Stable releases are requested manually. After the first release, a Friday check at 17:00 UTC can publish a patch for eligible dependency, security or Ubuntu package updates. An unchanged installation needs no weekly release.

[Latest stable release](https://github.com/yrmuq/wyoming-onnx-asr-docker/releases/latest) · [All releases](https://github.com/yrmuq/wyoming-onnx-asr-docker/releases)

### Docker / Self-Hosting

Use [docker-compose.yml](docker-compose.yml) with the published image.

```yaml
services:
  asr:
    image: ghcr.io/yrmuq/wyoming-onnx-asr-docker:${APP_TAG:-latest}
    restart: unless-stopped
    ports:
      - "10305:10305"
    environment:
      MODEL: gigaam-v4-ctc
      QUANTIZATION: int8
      THREADS: "2"
      LANGUAGE: ru
      LOG_LEVEL: info
      OFFLINE: "false"
    volumes:
      - models:/data
    read_only: true
    cap_drop: [ALL]
    security_opt: [no-new-privileges:true]
volumes:
  models:
```

1. Keep port `10305` reachable only on a trusted network. Wyoming sends unencrypted audio without authentication. If the port is occupied, change the left side of the mapping to a free port.
2. Run `docker compose up -d`. The first start downloads about 239 MiB from [Hugging Face](https://huggingface.co/istupakov/gigaam-v4-onnx) for the default model. No account is needed. Wait for `docker compose ps` to report `healthy`.
3. In Home Assistant, open **Settings → Devices & services → Add integration → Wyoming Protocol**. Enter the Docker host's LAN address and the published port.
4. In **Settings → Voice assistants**, edit the assistant, choose Russian and select **Wyoming ONNX ASR** for speech-to-text. Try “Включи свет на кухне”.

| Container Path | Purpose |
| --- | --- |
| `/data` | Verified model files. The named volume survives restarts and container replacement. Bind mounts must be writable by user `10001` for downloads. |

**Service updates.** Leave `APP_TAG` unset to follow stable releases, including major versions. Optionally set `APP_TAG` to a published version tag in a local `.env` file. Run `docker compose pull` followed by `docker compose up -d`. Keep the volume when removing the container.

**Model updates.** Each image pins its model revision. With downloads enabled, startup retrieves only missing files and checks their hashes. A new revision uses a separate directory. Keep downloads enabled for the first start after changing the model, precision or revision, then restore offline mode. Existing files are never replaced automatically. See [error codes](docs/errors.md) if verification fails.

---

## License & Attribution

The service is distributed under [`GPL-3.0-only`](LICENSE). Model files are downloaded separately under the [GigaAM model license](https://huggingface.co/istupakov/gigaam-v4-onnx/blob/main/LICENSE.txt).

| Component | Upstream | License | Integration Details |
| --- | --- | --- | --- |
| GigaAM v4 | [ai-sage/GigaAM-v4](https://huggingface.co/ai-sage/GigaAM-v4) · [istupakov/gigaam-v4-onnx](https://huggingface.co/istupakov/gigaam-v4-onnx) | `MIT` | Russian and English speech models |
| ONNX ASR | [istupakov/onnx-asr](https://github.com/istupakov/onnx-asr) | `MIT` | Feature extraction and decoding |
| ONNX Runtime | [microsoft/onnxruntime](https://github.com/microsoft/onnxruntime) | `MIT` | CPU inference |
| Wyoming | [OHF-Voice/wyoming](https://github.com/OHF-Voice/wyoming) | `MIT` | Protocol events and PCM conversion |
| NumPy | [numpy/numpy](https://github.com/numpy/numpy) | `BSD-3-Clause` and component licenses in the installed wheel | Audio arrays |
| audioop-lts | [AbstractUmbra/audioop](https://github.com/AbstractUmbra/audioop) | `PSF-2.0` | Resampling and channel conversion |
| Python | [python/cpython](https://github.com/python/cpython) | `PSF-2.0` | Service runtime |
| Ubuntu | [Canonical](https://hub.docker.com/_/ubuntu) | [Package-specific licenses](https://ubuntu.com/legal/intellectual-property-policy) | Container base |
| FlatBuffers | [google/flatbuffers](https://github.com/google/flatbuffers) | `Apache-2.0` | ONNX Runtime dependency |
| Protocol Buffers | [protocolbuffers/protobuf](https://github.com/protocolbuffers/protobuf) | `BSD-3-Clause` | Model serialization support |
| Packaging | [pypa/packaging](https://github.com/pypa/packaging) | `Apache-2.0 OR BSD-2-Clause` | Runtime version checks |
