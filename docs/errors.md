# Service errors

| Code | Meaning / Cause |
| --- | --- |
| ASR001 | The selected model, precision, language, log level or offline setting is unsupported. |
| ASR002 | The thread count or port is outside the accepted integer range. |
| ASR003 | Offline mode is enabled but a required file has not been downloaded yet. |
| ASR004 | A file does not match the pinned model revision. Back up the affected cache before replacing it. |
| ASR005 | Download failed. Check connectivity to Hugging Face and its file storage. |
| ASR006 | The data volume is inaccessible or cannot store the model. Check free space and write access for user 10001. |
| ASR007 | A Wyoming binary field exceeded 8 MiB. Send smaller chunks. |
| ASR008 | All 16 client connections are in use. |
| ASR009 | A Wyoming message is malformed or missing required fields. |
| ASR010 | The requested model differs from the one loaded by this instance. |
| ASR011 | The requested language is disabled or unsupported. |
| ASR012 | Audio must contain complete PCM frames, 8–192 kHz, 1–4 bytes per sample and one or two channels. |
| ASR013 | A command exceeded the 60-second audio buffer. |
| ASR014 | The recognizer could not process a command. Check model and memory availability. |
| ASR015 | ONNX Runtime could not initialize the model or complete warm-up. |
| ASR016 | The service cannot listen on the selected port. |
| ASR017 | The health check could not confirm a working Wyoming endpoint with the expected model. |
