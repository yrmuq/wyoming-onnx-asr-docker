# Short Russian commands on Intel N95

These measurements cover local speech-to-text. A voice assistant also waits for the speaker to stop, interprets the text, controls devices and may synthesize a reply. Those steps are outside the measured interval.

## Results

The published [test build](https://github.com/yrmuq/wyoming-onnx-asr-docker/actions/runs/52803794753) uses `gigaam-v4-ctc` INT8 by default. With two CPU threads the median response took 174 ms. A second 30-request run at the same setting gave 170 ms. Four threads were fastest in this run and left less CPU capacity for other services.

| CPU setting | Median | 95th percentile | Peak memory | Ready with cached model |
| --- | ---: | ---: | ---: | ---: |
| 1 thread | 269 ms | 349 ms | 375 MiB | 1.91 s |
| 2 threads | 174 ms | 216 ms | 375 MiB | 1.91 s |
| 3 threads | 143 ms | 310 ms | 375 MiB | 1.81 s |
| 4 threads | 119 ms | 182 ms | 376 MiB | 1.61 s |
| ONNX Runtime defaults | 129 ms | 756 ms | 482 MiB | 2.52 s |

Choose two threads to start on a shared host. Try four on a dedicated N95. Background load mattered. In an earlier run on the same host, the two-thread median reached 296 ms. Actual response times depend on the host.

The compressed Linux AMD64 image layers total 120.1 MiB. The default model adds about 238.7 MiB to persistent storage. The cache is separate from the image.

## Method

- Intel N95, four logical processors, CPU only, Linux x86_64. The service used the application and Python packages extracted from the verified published image with the host's Python 3.14.4. Docker startup and offline restart were tested separately by GitHub Actions.
- Home Assistant Core 2026.12.4 used its Wyoming integration over loopback. The service used Wyoming 1.12.0 and the client used 1.11.0. In a separate registration test, Home Assistant created an STT entity and returned “включи свет на кухне”.
- The [benchmark](../tests/home_assistant.py) sends six PCM samples in 40 ms chunks without waiting between chunks. Each setting uses a new process and five passes over the same files. The timer starts before the client connects and ends when Home Assistant returns the transcript. The first request counts. The 95th percentile is the 29th sorted time out of 30.
- The service loads and warms up once. Startup includes verification of cached files. The Linux process high-water mark (`VmHWM`) includes model loading and excludes the separate Home Assistant process. The comparison uses the same service with unmodified ONNX Runtime session options.
- All 30 requests in each row matched the expected commands. The other three INT8 variants also matched all six samples in a separate pass after ignoring case and sentence punctuation. A single phrase was checked on all four FP32 variants.

## Audio

Piper's Russian Irina medium voice generated these commands. The recordings were resampled to mono, 16-bit PCM at 16 kHz. Repeat measurements use files `t1.wav` through `t6.wav` in the order below. Only synthetic speech was used. This small set does not estimate accuracy with room noise, microphone distortion or different speakers.

| Command | Duration |
| --- | ---: |
| Включи свет на кухне | 1.83 s |
| Выключи свет в спальне | 2.10 s |
| Открой шторы | 1.45 s |
| Закрой дверь | 1.35 s |
| Какая температура в комнате | 2.04 s |
| Включи ночник | 1.39 s |
