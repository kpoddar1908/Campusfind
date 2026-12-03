from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from pathlib import Path
from datetime import datetime
from werkzeug.utils import secure_filename
from PIL import Image, ImageStat
import math
import uuid

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "campusfind.db"
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

app = Flask(__name__)
app.secret_key = "campusfind-development-key-change-before-deployment"
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_type TEXT NOT NULL,
                item_name TEXT NOT NULL,
                category TEXT NOT NULL,
                colour TEXT NOT NULL,
                location TEXT NOT NULL,
                event_date TEXT NOT NULL,
                description TEXT,
                contact TEXT NOT NULL,
                image_filename TEXT,
                status TEXT NOT NULL DEFAULT 'Active',
                created_at TEXT NOT NULL
            )
        """)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def image_colour_similarity(path_a, path_b):
    """Simple visual baseline: compare average RGB colour of two uploaded images."""
    try:
        with Image.open(path_a).convert("RGB") as img_a, Image.open(path_b).convert("RGB") as img_b:
            img_a.thumbnail((80, 80))
            img_b.thumbnail((80, 80))
            a = ImageStat.Stat(img_a).mean
            b = ImageStat.Stat(img_b).mean
            distance = math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))
            return max(0, 100 - (distance / 441.7 * 100))
    except Exception:
        return 0

def calculate_matches(report):
    opposite = "Found" if report["report_type"] == "Lost" else "Lost"
    conn = get_db()
    candidates = conn.execute(
        "SELECT * FROM reports WHERE report_type = ? AND status = 'Active' AND id != ? ORDER BY id DESC",
        (opposite, report["id"])
    ).fetchall()
    conn.close()

    results = []
    for candidate in candidates:
        category_score = 100 if report["category"].lower() == candidate["category"].lower() else 0
        colour_score = 100 if report["colour"].lower() == candidate["colour"].lower() else 0
        location_score = 100 if report["location"].lower() == candidate["location"].lower() else 0
        visual_score = 0
        if report["image_filename"] and candidate["image_filename"]:
            path_a = UPLOAD_DIR / report["image_filename"]
            path_b = UPLOAD_DIR / candidate["image_filename"]
            if path_a.exists() and path_b.exists():
                visual_score = image_colour_similarity(path_a, path_b)

        # Transparent prototype score: metadata is weighted more heavily than the basic colour feature.
        score = round(category_score * .35 + colour_score * .20 + location_score * .15 + visual_score * .30)
        reasons = []
        if category_score: reasons.append("same category")
        if colour_score: reasons.append("same colour")
        if location_score: reasons.append("same location")
        if visual_score >= 70: reasons.append("similar image colours")
        results.append({"report": candidate, "score": score, "reasons": reasons})
    return sorted(results, key=lambda item: item["score"], reverse=True)

@app.route("/")
def home():
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0]
    lost = conn.execute("SELECT COUNT(*) FROM reports WHERE report_type='Lost' AND status='Active'").fetchone()[0]
    found = conn.execute("SELECT COUNT(*) FROM reports WHERE report_type='Found' AND status='Active'").fetchone()[0]
    recent = conn.execute("SELECT * FROM reports ORDER BY id DESC LIMIT 4").fetchall()
    conn.close()
    return render_template("index.html", total=total, lost=lost, found=found, recent=recent)

@app.route("/dashboard")
def dashboard():
    conn = get_db()
    reports = conn.execute("SELECT * FROM reports ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("dashboard.html", reports=reports)

@app.route("/report", methods=["GET", "POST"])
def report():
    if request.method == "POST":
        report_type = request.form.get("report_type", "")
        item_name = request.form.get("item_name", "").strip()
        category = request.form.get("category", "").strip()
        colour = request.form.get("colour", "").strip()
        location = request.form.get("location", "").strip()
        event_date = request.form.get("event_date", "")
        description = request.form.get("description", "").strip()
        contact = request.form.get("contact", "").strip()
        image = request.files.get("image")

        if report_type not in {"Lost", "Found"} or not all([item_name, category, colour, location, event_date, contact]):
            flash("Please complete all required fields.", "error")
            return redirect(url_for("report"))
        filename = None
        if image and image.filename:
            if not allowed_file(image.filename):
                flash("Please upload a PNG, JPG, JPEG or WEBP image.", "error")
                return redirect(url_for("report"))
            ext = image.filename.rsplit(".", 1)[1].lower()
            filename = secure_filename(f"{uuid.uuid4().hex}.{ext}")
            image.save(UPLOAD_DIR / filename)

        conn = get_db()
        cursor = conn.execute("""
            INSERT INTO reports
            (report_type, item_name, category, colour, location, event_date, description, contact, image_filename, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (report_type, item_name, category, colour, location, event_date, description, contact, filename, datetime.now().isoformat(timespec="minutes")))
        report_id = cursor.lastrowid
        conn.commit()
        conn.close()
        flash("Your report has been submitted successfully.", "success")
        return redirect(url_for("matches", report_id=report_id))
    return render_template("report.html")

@app.route("/matches/<int:report_id>")
def matches(report_id):
    conn = get_db()
    report = conn.execute("SELECT * FROM reports WHERE id=?", (report_id,)).fetchone()
    conn.close()
    if not report:
        flash("Report not found.", "error")
        return redirect(url_for("dashboard"))
    results = calculate_matches(report)
    return render_template("matches.html", report=report, results=results)

@app.route("/status/<int:report_id>", methods=["POST"])
def update_status(report_id):
    status = request.form.get("status", "Active")
    if status not in {"Active", "Matched", "Returned"}:
        status = "Active"
    with get_db() as conn:
        conn.execute("UPDATE reports SET status=? WHERE id=?", (status, report_id))
    flash("Report status updated.", "success")
    return redirect(url_for("dashboard"))

@app.errorhandler(413)
def too_large(error):
    flash("Image is too large. Maximum file size is 5 MB.", "error")
    return redirect(url_for("report"))

init_db()

if __name__ == "__main__":
    app.run(debug=True)
