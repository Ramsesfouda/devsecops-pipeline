"""Small JSON API used as the target of the DevSecOps pipeline.

Endpoints:
  GET /            service name and version
  GET /healthz     liveness and readiness probe
  GET /api/hash    SHA-256 of the "text" query parameter (input validation is exercised by DAST)

Every response carries strict security headers; the DAST stage fails if they disappear.
"""

import hashlib
import os

from flask import Flask, jsonify, request

MAX_TEXT_LENGTH = 1024

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Embedder-Policy": "require-corp",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cache-Control": "no-store",
}


@app.after_request
def add_security_headers(response):
    response.headers.update(SECURITY_HEADERS)
    return response


@app.get("/")
def index():
    return jsonify(service="devsecops-pipeline", version=os.environ.get("APP_VERSION", "dev"))


@app.get("/healthz")
def healthz():
    return jsonify(status="ok")


@app.get("/api/hash")
def hash_text():
    text = request.args.get("text", "")
    if not text:
        return jsonify(error="query parameter 'text' is required"), 400
    if len(text) > MAX_TEXT_LENGTH:
        return jsonify(error=f"'text' must be at most {MAX_TEXT_LENGTH} characters"), 413
    return jsonify(algorithm="sha256", digest=hashlib.sha256(text.encode()).hexdigest())


@app.errorhandler(404)
def not_found(_error):
    return jsonify(error="not found"), 404


@app.errorhandler(405)
def method_not_allowed(_error):
    return jsonify(error="method not allowed"), 405
