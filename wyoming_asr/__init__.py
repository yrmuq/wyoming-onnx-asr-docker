"""Local speech recognition over Wyoming."""

from pathlib import Path

VERSION = (Path(__file__).parent.parent / "VERSION").read_text().strip()
DEV = "-dev." in VERSION or VERSION == "0.0.0"
NAME = "Wyoming ONNX ASR" + (" dev" if DEV else "")
