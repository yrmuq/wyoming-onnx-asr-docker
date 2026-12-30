"""GigaAM v4 model selection, integrity checks and CPU inference."""

import hashlib
import json
import logging
import os
import tempfile
from pathlib import Path
from urllib.request import urlopen

from .settings import ServiceError, Settings

MANIFEST = json.loads(Path(__file__).with_name("weights.json").read_text())
REVISION = MANIFEST["revision"]
SOURCE = "https://huggingface.co/istupakov/gigaam-v4-onnx"
_LOG = logging.getLogger(__name__)


def filenames(model: str, precision: str) -> list[str]:
    head = "_e2e" if "-e2e-" in model else ""
    kind = model.rsplit("-", 1)[1]
    suffix = ".int8.onnx" if precision == "int8" else ".onnx"
    graphs = ["v4_ctc"] if kind == "ctc" else [
        "v4_rnnt_encoder", f"v4_rnnt{head}_decoder", f"v4_rnnt{head}_joint"
    ]
    return ["config.json", f"v4_{kind}{head}_vocab.txt", *(g + suffix for g in graphs)]


def verify(path: Path, expected: str) -> None:
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ServiceError("ASR004", "Model file failed its integrity check")


def obtain(path: Path, expected: str, offline: bool) -> None:
    if path.exists():
        verify(path, expected)
        return
    if offline:
        raise ServiceError("ASR003", f"Missing {path.name} in offline mode")
    _LOG.info("Downloading %s", path.name)
    with tempfile.NamedTemporaryFile(dir=path.parent) as temp:
        try:
            with urlopen(f"{SOURCE}/resolve/{REVISION}/{path.name}", timeout=60) as response:
                while block := response.read(1024 * 1024):
                    temp.write(block)
        except OSError as exc:
            raise ServiceError("ASR005", f"Could not download {path.name}") from exc
        temp.flush()
        verify(Path(temp.name), expected)
        try:
            os.link(temp.name, path)
        except FileExistsError:
            # A second container may have finished the same download.
            verify(path, expected)


def prepare(settings: Settings) -> Path:
    directory = settings.data / "gigaam-v4" / REVISION
    try:
        directory.mkdir(parents=True, exist_ok=True)
        for name in filenames(settings.model, settings.precision):
            obtain(directory / name, MANIFEST["files"][name], settings.offline)
    except OSError as exc:
        raise ServiceError("ASR006", "Cannot read or write the model directory") from exc
    return directory


class GigaAM:
    source = SOURCE

    def __init__(self, settings: Settings):
        # ONNX Runtime checks this before its first native import.
        os.environ["ORT_DISABLE_TELEMETRY"] = "1"
        import numpy as np
        import onnx_asr
        import onnxruntime as ort

        ort.disable_telemetry_events()
        directory = prepare(settings)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = settings.threads
        opts.inter_op_num_threads = 1
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        opts.add_session_config_entry("session.disable_prepacking", "1")
        opts.enable_cpu_mem_arena = False
        self.model = onnx_asr.load_model(
            settings.model, path=directory,
            quantization="int8" if settings.precision == "int8" else None,
            sess_options=opts, providers=["CPUExecutionProvider"],
        )
        self.model.recognize(np.zeros(8000, dtype=np.float32), sample_rate=16000)

    def recognize(self, audio: bytearray, language: str) -> str:
        # GigaAM v4 is bilingual. Only models with language selection need this hint.
        import numpy as np

        samples = np.frombuffer(audio, dtype="<i2").astype(np.float32)
        samples *= 1 / 32768
        if samples.size < 512:
            samples = np.pad(samples, (0, 512 - samples.size))
        return self.model.recognize(samples, sample_rate=16000).strip()
