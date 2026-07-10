import os
import base64
import traceback
from flask import Flask, request, jsonify, render_template, send_file
from flask_cors import CORS
from services.pipeline_orchestrator import run_pipeline
from pipeline.history_service import init_db, save_history, get_history, get_history_item, delete_history_item, clear_history

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = "storage/uploads"
RESULT_FOLDER = "storage/results"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(RESULT_FOLDER, exist_ok=True)

# Initialise DB on startup
init_db()


@app.route("/")
def home():
    return render_template("dashboard.html")


@app.route("/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    print(f"[UPLOAD] Received filename: {file.filename}")

    try:
        path = os.path.join(UPLOAD_FOLDER, file.filename)
        file.save(path)

        result = run_pipeline(path)

        # Save to history
        save_history(filename=file.filename, image_path=path, result=result)

        response = dict(result)
        response.update({
            "structured_data": {
                k: v for k, v in result.items() if k != "_word_boxes"
            }
        })
        return jsonify(response)
    except Exception as exc:
        print("[UPLOAD] ERROR:", repr(exc))
        traceback.print_exc()

        payload = {
            "error": "Upload processing failed",
            "message": str(exc),
            "exception_type": type(exc).__name__,
        }
        if app.debug:
            payload["traceback"] = traceback.format_exc()
        return jsonify(payload), 500


# ── HISTORY ENDPOINTS ──────────────────────────────────────────────────────────

@app.route("/history", methods=["GET"])
def history_list():
    """Return list of history records (newest first)."""
    items = get_history(limit=50)
    return jsonify(items)


@app.route("/history/<int:record_id>", methods=["GET"])
def history_detail(record_id):
    """Return a single history record with full extraction result."""
    item = get_history_item(record_id)
    if not item:
        return jsonify({"error": "Not found"}), 404
    return jsonify(item)


@app.route("/history/<int:record_id>/image", methods=["GET"])
def history_image(record_id):
    """Serve the original uploaded image for a history record."""
    item = get_history_item(record_id)
    if not item:
        return jsonify({"error": "Not found"}), 404
    image_path = item["image_path"]
    if not os.path.exists(image_path):
        return jsonify({"error": "Image file not found"}), 404
    return send_file(image_path)


@app.route("/history/<int:record_id>", methods=["DELETE"])
def history_delete(record_id):
    """Delete a single history record."""
    ok = delete_history_item(record_id)
    return jsonify({"deleted": ok})


@app.route("/history/clear", methods=["POST"])
def history_clear():
    """Delete all history records."""
    n = clear_history()
    return jsonify({"cleared": n})


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
