# Repository Map

- `wyoming_asr/settings.py` validates deployment settings. `__init__.py` selects the channel from `VERSION`.
- `__main__.py` starts the service after warm-up. `server.py` uses Wyoming for discovery, audio conversion and per-client requests. Its recognizer interface separates inference from the protocol.
- `gigaam.py` verifies files against `weights.json` and runs onnx-asr with ONNX Runtime and NumPy. Add new engine adapters at startup and extend model selection in settings.
- `health.py` checks the advertised program and model without a second inference session.
- `Dockerfile`, `requirements.txt` and `docker-compose.yml` package and run the CPU service.
- `tests/` covers configuration, storage, Wyoming and the Home Assistant provider. `packaging/` checks the built image and offline restart.
- `.github/project.yml` and workflow callers connect builds, checks, release and recovery to the shared GitHub workflows. Renovate inherits the central policy.
- `docs/errors.md` lists service errors.
- `docs/performance.md` records the Home Assistant test procedure, timing boundaries and memory measurements.
