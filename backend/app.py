"""Flask API for the AI Agent Workflow application."""
import os
from dotenv import load_dotenv

# Load .env BEFORE importing anything that reads env vars.
load_dotenv()

from flask import Flask, jsonify, request
from flask_cors import CORS

from workflow import process_request

app = Flask(__name__)
CORS(app)  # allow the React dev server


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "model": "gemini-2.5-flash"})


@app.route("/api/process", methods=["POST"])
def process():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()

    if not text:
        return jsonify({"error": "Field 'text' is required and cannot be empty."}), 400
    if len(text) > 10_000:
        return jsonify({"error": "Request text too long (max 10,000 chars)."}), 400

    try:
        result = process_request(text)
        return jsonify(result), 200
    except RuntimeError as e:
        # Config-level errors (e.g. missing API key)
        return jsonify({"error": "Configuration error", "details": str(e)}), 500
    except ValueError as e:
        # LLM returned malformed JSON
        return jsonify({"error": "LLM output parse failed", "details": str(e)}), 502
    except Exception as e:
        return jsonify({"error": "Workflow failed", "details": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("FLASK_PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
