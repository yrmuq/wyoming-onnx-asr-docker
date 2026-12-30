## Required Behavior

- Keep audio and transcripts out of logs even at debug level because commands can contain private information.
- Never refresh models at startup when the selected files already pass verification. Voice control must survive an internet outage.
- Require a successful warm-up before accepting connections so Home Assistant sees a ready recognizer.

## External Compatibility Constraints

- GigaAM v4 accepts both Russian and English without a language selector. Only advertise languages enabled for the assistant.
- Home Assistant detects the end of the command. Keep external voice activity detection enabled until a recognizer can return results before audio-stop.
- Disable ONNX Runtime telemetry before the first native import. Disabling it only through the session API is too late for initialization.
