import os
import re
import secrets
import sqlite3
from datetime import datetime, timezone
from urllib.parse import urlparse

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, redirect, render_template, request

load_dotenv()
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-this-secret-before-deploying")
DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "links.db")
ALIAS_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{3,40}$")


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            original_url TEXT NOT NULL,
            created_at TEXT NOT NULL,
            clicks INTEGER NOT NULL DEFAULT 0
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_links_created ON links(created_at)")


def validate_url(value):
    if not isinstance(value, str) or not value or len(value) > 4096 or any(c.isspace() for c in value):
        return False
    try:
        parsed = urlparse(value)
        return parsed.scheme in ("http", "https") and bool(parsed.hostname) and parsed.username is None and parsed.password is None
    except ValueError:
        return False


def base_url():
    return request.host_url.rstrip("/")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/links", methods=["GET"])
def get_links():
    with get_db() as conn:
        links = conn.execute("SELECT id, code, original_url, created_at, clicks FROM links ORDER BY id DESC LIMIT 500").fetchall()
        stats = conn.execute("SELECT COUNT(*) AS total_links, COALESCE(SUM(clicks), 0) AS total_clicks FROM links").fetchone()
    return jsonify({
        "links": [{"id": x["id"], "code": x["code"], "original_url": x["original_url"],
                   "short_url": f"{base_url()}/{x['code']}", "created_at": x["created_at"], "clicks": x["clicks"]} for x in links],
        "stats": {"total_links": stats["total_links"], "total_clicks": stats["total_clicks"]}
    })


@app.route("/api/links", methods=["POST"])
def create_link():
    data = request.get_json(silent=True) or {}
    original_url = data.get("url", "").strip() if isinstance(data.get("url", ""), str) else ""
    custom_alias = data.get("alias", "").strip() if isinstance(data.get("alias", ""), str) else ""
    if not validate_url(original_url):
        return jsonify(error="لطفاً یک لینک معتبر با http یا https وارد کنید."), 400
    if custom_alias and not ALIAS_PATTERN.fullmatch(custom_alias):
        return jsonify(error="شناسه باید ۳ تا ۴۰ کاراکتر و شامل حروف انگلیسی، عدد، خط تیره یا زیرخط باشد."), 400

    with get_db() as conn:
        if custom_alias:
            code = custom_alias
            if conn.execute("SELECT 1 FROM links WHERE code = ?", (code,)).fetchone():
                return jsonify(error="این شناسه قبلاً استفاده شده است."), 409
        else:
            code = secrets.token_urlsafe(6)
            while conn.execute("SELECT 1 FROM links WHERE code = ?", (code,)).fetchone():
                code = secrets.token_urlsafe(6)
        created_at = datetime.now(timezone.utc).isoformat()
        conn.execute("INSERT INTO links (code, original_url, created_at) VALUES (?, ?, ?)", (code, original_url, created_at))
    return jsonify(message="لینک ساخته شد.", code=code, short_url=f"{base_url()}/{code}", original_url=original_url), 201


@app.route("/api/links/<int:link_id>", methods=["DELETE"])
def delete_link(link_id):
    with get_db() as conn:
        cursor = conn.execute("DELETE FROM links WHERE id = ?", (link_id,))
        if cursor.rowcount == 0:
            return jsonify(error="لینک پیدا نشد."), 404
    return jsonify(message="لینک حذف شد.")


@app.route("/<string:code>")
def redirect_link(code):
    with get_db() as conn:
        link = conn.execute("SELECT original_url FROM links WHERE code = ?", (code,)).fetchone()
        if not link:
            abort(404)
        conn.execute("UPDATE links SET clicks = clicks + 1 WHERE code = ?", (code,))
    return redirect(link["original_url"], code=302)


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return jsonify(error="موردی پیدا نشد."), 404
    return render_template("index.html", not_found=True), 404


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=True)
