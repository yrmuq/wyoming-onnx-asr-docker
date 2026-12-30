"""Deployment settings. All defaults work with a single persistent /data volume."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from . import DEV

MODELS = ("gigaam-v4-ctc", "gigaam-v4-e2e-ctc", "gigaam-v4-rnnt", "gigaam-v4-e2e-rnnt")


class ServiceError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Settings:
    model: str
    precision: str
    threads: int
    languages: tuple[str, ...]
    log_level: str
    data: Path
    offline: bool
    port: int

    @classmethod
    def read(cls, env: Mapping[str, str]):
        def choice(key, default, values):
            value = env.get(key, default).strip().lower()
            if value not in values:
                raise ServiceError("ASR001", f"{key} must be one of {', '.join(values)}")
            return value

        def integer(key, default, maximum):
            try:
                value = int(env.get(key, default))
            except ValueError:
                value = 0
            if not 1 <= value <= maximum:
                raise ServiceError("ASR002", f"{key} must be between 1 and {maximum}")
            return value

        language = choice("LANGUAGE", "ru", ("ru", "en", "auto"))
        return cls(
            model=choice("MODEL", MODELS[0], MODELS),
            precision=choice("QUANTIZATION", "int8", ("int8", "fp32")),
            threads=integer("THREADS", 2, 256),
            languages=("ru", "en") if language == "auto" else (language,),
            log_level=choice("LOG_LEVEL", "info", ("debug", "info", "warning", "error")).upper(),
            data=Path(env.get("DATA_DIR", "/data")) / ("dev" if DEV else "stable"),
            offline=choice("OFFLINE", "false", ("true", "false")) == "true",
            port=integer("PORT", 10305, 65535),
        )
