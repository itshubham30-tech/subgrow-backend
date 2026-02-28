from __future__ import annotations

from flask import jsonify


def ok(message: str = "", data: dict | list | None = None, http_code: int = 200):
    payload = data if data is not None else {}
    return jsonify({"status": True, "message": message, "data": payload}), http_code


def fail(message: str = "", data: dict | None = None, http_code: int = 400):
    return jsonify({"status": False, "message": message, "data": data or {}}), http_code

