# LiveKit Agent Generator

Generate production-ready LiveKit voice agents from a web form in under 60 seconds.

## What this is

LiveKit Agent Generator is a pragmatic onboarding accelerator: collect business context once, then generate runnable LiveKit voice agent files plus config artifacts. It is built for the same repetitive setup loops a forward-deployed engineer typically handles when standing up customer pilots quickly.

## How it works

The app serves a single-page form, transforms inputs into a system prompt and config, and renders version-compatible Python templates into a business-specific output directory.

```text
Web Form -> Generator (generate.py) -> Agent Files + Config
                                     |- agent_voice.py    (web/mobile)
                                     |- agent_phone.py    (inbound SIP)
                                     '- agent_outbound.py (future scaffold)
```

## Tested versions

- Python: `3.13`
- LiveKit Agents: `1.5.0`
- LiveKit RTC Python: `1.0.25` (transitive dependency)

The generated templates are aligned to the APIs in these versions.

## Generated agents

### Voice Assistant (`agent_voice.py`)
- STT: Deepgram Nova-3
- LLM: OpenAI GPT-4o-mini
- TTS: Cartesia
- VAD: Silero
- Publishes transcript events back to the room
- Designed for web/mobile frontends and Agents Playground testing

### Phone Receptionist (`agent_phone.py`)
- Same model pipeline as the voice assistant
- Uses telephony-oriented noise cancellation settings
- Designed for inbound voice calls through LiveKit telephony

### Outbound Caller (`agent_outbound.py`)
- Generated as a **future implementation scaffold**
- Contains a clearly commented outbound workflow block
- Intentionally raises `NotImplementedError` until SIP trunk policy and call-flow decisions are finalized

## Setup

1. Clone this repo.
2. Create and activate a virtual environment.
3. Install dependencies:
   - `pip install -r requirements.txt`
4. Create `.env.local` from `.env.local.example` and fill required keys.
5. Run:
   - `python generate.py`
6. Open [http://localhost:5050](http://localhost:5050) and submit the form.

## Environment variables

Required for generation:

- `LIVEKIT_URL`
- `LIVEKIT_API_KEY`
- `LIVEKIT_API_SECRET`
- `OPENAI_API_KEY`
- `DEEPGRAM_API_KEY`
- `CARTESIA_API_KEY`
- `CARTESIA_VOICE_ID`

Optional:

- `LIVEKIT_SIP_TRUNK_ID` (needed only when you later enable outbound)

## Health and validation

- `GET /health` returns status, missing env keys, and discovered templates.
- `POST /generate` validates required form fields and required env vars.
- Outbound selection without a SIP trunk ID returns a warning in the response payload.

## Running generated agents

```bash
cd output/your-business/
python agent_voice.py console   # local console loop
python agent_voice.py dev       # register worker for cloud dispatch/playground
python agent_phone.py dev       # inbound phone testing
```

On Windows, if console output encoding errors appear, run with UTF-8:

```powershell
$env:PYTHONIOENCODING='utf-8'
python agent_voice.py console
```

## Architecture decisions

- **GPT-4o-mini**: chosen for low-latency and lower voice-session cost.
- **Deepgram Nova-3**: strong telephony and realtime transcription quality.
- **Cartesia**: low-latency TTS path for conversational turn-taking.
- **Silero VAD**: reliable, bundled VAD in the LiveKit stack.
- **Version pinning**: dependencies are pinned to avoid template/API drift.

## Deployment notes

- This repo is optimized for local development and pilot workflows.
- For cloud deployment, keep generated agent folders independent per customer/business.
- Never commit real `.env.local` values.

## Roadmap

- Voice-based onboarding flow (replace web form with conversational intake)
- One-command Cloud deploy bootstrap
- Optional frontend starter with LiveKit React Components
- Production-ready outbound implementation gated behind policy checks

## Resources

- [LiveKit Agents docs](https://docs.livekit.io/agents/)
- [LiveKit Python examples](https://github.com/livekit-examples/python-agents-examples)
- [LiveKit Cloud dashboard](https://cloud.livekit.io)
