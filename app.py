import os
import json
import logging

from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
import google.generativeai as genai

# ---------------------------------------------------------------------------
# App configuration
# ---------------------------------------------------------------------------

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-me")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")


def get_model():
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "No Gemini API key found. Create a .env file and set GEMINI_API_KEY=your_key_here, then restart the server."
        )

    genai.configure(api_key=GEMINI_API_KEY)
    return genai.GenerativeModel(GEMINI_MODEL)


TONE_GUIDANCE = {
    "professional": "polished, respectful, and confident, suitable for a formal B2B audience",
    "casual": "warm, conversational, and relaxed, like writing to a peer",
    "bold": "direct, punchy, and confident, gets straight to the point without small talk",
    "friendly": "personable and enthusiastic, builds rapport before making the ask",
}

LENGTH_GUIDANCE = {
    "short": "very short, no more than 60 words in the body",
    "medium": "concise, around 90-130 words in the body",
    "long": "a slightly longer, more detailed pitch, around 150-200 words in the body",
}


def build_system_prompt():
    return (
        "You are an expert B2B sales copywriter who specializes in writing "
        "high-converting cold outreach emails. You write emails that are "
        "personalized, concise, free of generic filler ('I hope this email "
        "finds you well', 'I wanted to reach out'), and that lead to a clear, "
        "low-friction call to action. You never invent specific facts, "
        "statistics, or client names that were not provided to you.\n\n"
        "You must respond with ONLY a valid JSON object (no markdown code "
        "fences, no commentary) with exactly these keys:\n"
        '{"subject": "<email subject line>", '
        '"body": "<full email body, using \\n for line breaks>", '
        '"ps_line": "<optional short P.S. line, or an empty string>"}'
    )


def build_user_prompt(data):
    tone_desc = TONE_GUIDANCE.get(data["tone"], TONE_GUIDANCE["professional"])
    length_desc = LENGTH_GUIDANCE.get(data["length"], LENGTH_GUIDANCE["medium"])
    
    lines = [
        f"Write a cold outreach email from {data['sender_name']}"
        + (f" at {data['sender_company']}" if data["sender_company"] else "")
        + f" to {data['recipient_name']}"
        + (f", who works as {data['recipient_role']}" if data["recipient_role"] else "")
        + (f" at {data['recipient_company']}" if data["recipient_company"] else "")
        + ".",
        f"What is being offered / the value proposition: {data['value_prop']}.",
    ]

    if data.get("pain_point"):
        lines.append(f"A relevant pain point or opportunity for the recipient: {data['pain_point']}.")

    if data.get("call_to_action"):
        lines.append(f"The desired call to action is: {data['call_to_action']}.")
    else:
        lines.append("End with a low-friction call to action, such as asking for a brief 15-minute call.")

    lines.append(f"Tone: {tone_desc}.")
    lines.append(f"Length: {length_desc}.")
    lines.append(
        "Do not use placeholder brackets like [Company Name] -- use the exact "
        "names given above. Sign off using the sender's name."
    )

    lines.append(f"Write the entire email in {data['language']}.")
    
    if data.get("is_followup"):
        lines.append(
            "IMPORTANT: This is a polite FOLLOW-UP email, sent because the "
            "recipient did not respond to the first message. Keep it noticeably "
            "shorter than a first-touch email, reference that this is a gentle "
            "nudge, and add a small new piece of value or a rephrased CTA "
            "rather than repeating the first email verbatim."
        )
    
    return "\n".join(lines)


def parse_ai_json(raw_text):
    cleaned = raw_text.strip()

    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse model output as JSON: %s", raw_text)
        raise ValueError("The AI response could not be parsed. Please try again.") from exc

    return {
        "subject": parsed.get("subject", "").strip(),
        "body": parsed.get("body", "").strip(),
        "ps_line": parsed.get("ps_line", "").strip(),
    }


REQUIRED_FIELDS = ["sender_name", "recipient_name", "value_prop"]


def validate_and_clean(payload):
    if not isinstance(payload, dict):
        return None, "Invalid request format."

    cleaned = {}
    for key in [
        "sender_name", "sender_company", "recipient_name", "recipient_role",
        "recipient_company", "value_prop", "pain_point", "call_to_action", "language",
    ]:
        value = payload.get(key, "")
        cleaned[key] = str(value).strip()[:400] if value else ""
    
    cleaned["tone"] = payload.get("tone") if payload.get("tone") in TONE_GUIDANCE else "professional"
    cleaned["length"] = payload.get("length") if payload.get("length") in LENGTH_GUIDANCE else "medium"
    cleaned["is_followup"] = bool(payload.get("is_followup", False))
    cleaned["language"] = payload.get("language", "English").strip() or "English"
    missing = [f for f in REQUIRED_FIELDS if not cleaned.get(f)]
    if missing:
        friendly_names = ", ".join(m.replace("_", " ") for m in missing)
        return None, f"Please fill in the required field(s): {friendly_names}."

    return cleaned, None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/generate", methods=["POST"])
def generate_email():
    payload = request.get_json(silent=True) or {}
    data, error = validate_and_clean(payload)

    if error:
        return jsonify({"error": error}), 400

    system_prompt = build_system_prompt()
    user_prompt = build_user_prompt(data)

    try:
        model = get_model()

        final_prompt = f"{system_prompt}\n\nUSER REQUEST:\n{user_prompt}"

        response = model.generate_content(final_prompt)
        raw_text = response.text
        result = parse_ai_json(raw_text)
        return jsonify(result), 200

    except RuntimeError as exc:
        logger.warning("Configuration error: %s", exc)
        return jsonify({"error": str(exc)}), 500

    except ValueError as exc:
        return jsonify({"error": str(exc)}), 500

    except Exception:
        logger.exception("Unexpected error during email generation")
        return jsonify({"error": "Something went wrong while generating the email. Please try again."}), 500


@app.route("/health")
def health():
    return jsonify({"status": "ok", "api_key_configured": bool(GEMINI_API_KEY)})


@app.errorhandler(404)
def not_found(_error):
    return jsonify({"error": "Not found."}), 404


@app.errorhandler(500)
def server_error(_error):
    return jsonify({"error": "Internal server error."}), 500


if __name__ == "__main__":
    debug_mode = os.getenv("FLASK_DEBUG", "true").lower() == "true"
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=debug_mode)