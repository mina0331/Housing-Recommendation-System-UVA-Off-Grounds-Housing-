from flask import Flask, jsonify, render_template
from sqlalchemy.engine import make_url

from model import DATABASE_URL, check_database_connection

app = Flask(__name__)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/health/db")
def health_db():
    try:
        check_database_connection()
        safe_url = make_url(DATABASE_URL).render_as_string(hide_password=True)
        return jsonify({"status": "ok", "database_url": safe_url})
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


if __name__ == "__main__":
    app.run(debug=True)
