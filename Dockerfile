FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd AS packages

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/site \
    ORT_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_TELEMETRY=1 OPENBLAS_NUM_THREADS=1
WORKDIR /app

RUN --mount=type=bind,source=requirements.txt,target=/requirements.txt \
    set -eu; \
    export DEBIAN_FRONTEND=noninteractive; \
    apt-get update; \
    apt-get -y upgrade; \
    apt-get install -y --no-install-recommends ca-certificates python3 python3-pip-whl libgomp1; \
    PYTHONPATH="$(echo /usr/share/python-wheels/pip-*.whl)" python3 -m pip install \
      --disable-pip-version-check --no-cache-dir --no-compile --require-hashes \
      --only-binary=:all: --target=/opt/site -r /requirements.txt; \
    apt-get purge -y python3-pip-whl; \
    rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*; \
    find /opt/site/numpy -type d -name tests -prune -exec rm -rf '{}' +; \
    install -d -o 10001 -g 10001 /data; \
    python3 -c 'import numpy, onnxruntime, onnx_asr, wyoming, audioop'

COPY wyoming_asr/ wyoming_asr/
COPY VERSION LICENSE ./
USER 10001:10001
EXPOSE 10305
HEALTHCHECK --interval=30s --start-period=5m --start-interval=3s --timeout=5s --retries=3 \
    CMD ["python3", "-m", "wyoming_asr.health"]
ENTRYPOINT ["python3", "-m", "wyoming_asr"]
