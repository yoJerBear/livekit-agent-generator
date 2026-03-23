import json
import logging
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values, load_dotenv
from flask import Flask, jsonify, request, send_from_directory

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
TEMPLATES_DIR = ROOT / "templates"
OUTPUT_DIR = ROOT / "output"
ROOT_ENV = ROOT / ".env.local"

load_dotenv(ROOT_ENV)

app = Flask(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("generator")
REQUIRED_ENV_KEYS = [
    "LIVEKIT_URL",
    "LIVEKIT_API_KEY",
    "LIVEKIT_API_SECRET",
    "OPENAI_API_KEY",
    "DEEPGRAM_API_KEY",
    "CARTESIA_API_KEY",
    "CARTESIA_VOICE_ID",
]


def slugify(value: str) -> str:
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9\s-]", "", value)
    value = re.sub(r"[\s_-]+", "-", value)
    value = re.sub(r"^-+|-+$", "", value)
    return value or "business"


def tone_guidance(tone: str) -> str:
    mapping = {
        "Professional": "Use clear, polite, businesslike language and stay on-topic.",
        "Friendly": "Sound warm and approachable while staying concise and helpful.",
        "Concise": "Keep responses brief and direct with minimal filler.",
        "Empathetic": "Acknowledge user concerns and respond with supportive language.",
    }
    return mapping.get(tone, "Use an adaptive tone that matches the caller's needs.")


def build_instructions(payload: dict) -> str:
    return "\n".join(
        [
            f"You are {payload.get('agent_name', '').strip()}, a voice AI assistant for {payload.get('business_name', '').strip()}.",
            f"Tone: {payload.get('agent_tone', '').strip()} - {tone_guidance(payload.get('agent_tone', ''))}",
            f"Primary use case: {payload.get('use_case', '').strip()}",
            f"Opening greeting: {payload.get('greeting', '').strip()}",
            "FAQ knowledge:",
            f"Q: {payload.get('faq_1_q', '').strip()} A: {payload.get('faq_1_a', '').strip()}",
            f"Q: {payload.get('faq_2_q', '').strip()} A: {payload.get('faq_2_a', '').strip()}",
            "Keep responses concise. You are speaking - no markdown, no bullet points, no emojis.",
            "If you cannot answer a question, say so honestly and offer to connect them with a human.",
        ]
    )


def render_template(template_text: str, replacements: dict) -> str:
    result = template_text
    for key, value in replacements.items():
        result = result.replace(f"{{{{{key}}}}}", value)
    return result


def missing_env_keys() -> list[str]:
    env_values = dotenv_values(ROOT_ENV)
    return [key for key in REQUIRED_ENV_KEYS if not str(env_values.get(key, "")).strip()]


@app.get("/")
def index():
    return send_from_directory(str(WEB_DIR), "index.html")


@app.get("/health")
def health():
    missing = missing_env_keys()
    status = "ok" if not missing else "degraded"
    return (
        jsonify(
            {
                "status": status,
                "missing_env_keys": missing,
                "templates_present": sorted([p.name for p in TEMPLATES_DIR.glob("*.tmpl")]),
            }
        ),
        200 if not missing else 503,
    )


@app.post("/generate")
def generate():
    payload = request.get_json(silent=True) or {}
    logger.info("generate request received: %s", {"needs_phone": payload.get("needs_phone"), "needs_outbound": payload.get("needs_outbound")})
    required = ["business_name", "use_case", "agent_tone", "agent_name", "greeting"]
    missing = [field for field in required if not str(payload.get(field, "")).strip()]
    if missing:
        return (
            jsonify({"success": False, "error": f"Missing required fields: {', '.join(missing)}"}),
            400,
        )

    business_slug = slugify(payload["business_name"])
    destination = OUTPUT_DIR / business_slug
    destination.mkdir(parents=True, exist_ok=True)

    env_values = dotenv_values(ROOT_ENV)
    missing_keys = missing_env_keys()
    if missing_keys:
        return (
            jsonify(
                {
                    "success": False,
                    "error": f"Missing required environment variables: {', '.join(missing_keys)}",
                }
            ),
            400,
        )

    warnings = []
    if bool(payload.get("needs_outbound")) and not str(env_values.get("LIVEKIT_SIP_TRUNK_ID", "")).strip():
        warnings.append(
            "Outbound was requested, but LIVEKIT_SIP_TRUNK_ID is not set. "
            "The generated outbound file is scaffold-only for future implementation."
        )

    instructions = build_instructions(payload)
    replacements = {
        "AGENT_NAME": payload["agent_name"].strip(),
        "BUSINESS_NAME": payload["business_name"].strip(),
        "INSTRUCTIONS": json.dumps(instructions),
        "CARTESIA_VOICE_ID": str(env_values.get("CARTESIA_VOICE_ID", "")).strip(),
        "SIP_TRUNK_ID": str(env_values.get("LIVEKIT_SIP_TRUNK_ID", "")).strip(),
        "GREETING": json.dumps(payload["greeting"].strip()),
    }

    requested_types = ["voice"]
    if bool(payload.get("needs_phone")):
        requested_types.append("phone")
    if bool(payload.get("needs_outbound")):
        requested_types.append("outbound")

    created_files = []
    for agent_type in requested_types:
        template_path = TEMPLATES_DIR / f"agent_{agent_type}.py.tmpl"
        if not template_path.exists():
            return (
                jsonify({"success": False, "error": f"Template not found: {template_path.name}"}),
                500,
            )

        output_name = f"agent_{agent_type}.py"
        output_path = destination / output_name
        rendered = render_template(template_path.read_text(encoding="utf-8"), replacements)
        output_path.write_text(rendered, encoding="utf-8")
        created_files.append(output_name)

    config = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": payload,
    }
    (destination / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    created_files.append("config.json")

    if ROOT_ENV.exists():
        shutil.copy2(ROOT_ENV, destination / ".env.local")
        created_files.append(".env.local")

    return jsonify(
        {
            "success": True,
            "files": created_files,
            "output_dir": f"output/{business_slug}/",
            "warnings": warnings,
        }
    )


if __name__ == "__main__":
    logger.info("starting generator on http://127.0.0.1:5050")
    app.run(debug=True, port=5050)
