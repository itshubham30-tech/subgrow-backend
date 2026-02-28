from __future__ import annotations

from flask import Flask, jsonify
from mysql.connector import Error as MySQLError
from werkzeug.exceptions import MethodNotAllowed


class APIError(Exception):
    def __init__(self, message: str, status_code: int = 400, data: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.data = data or {}


def _resp(message: str, status: bool = False, data: dict | None = None, http_code: int = 400):
    return jsonify({"status": status, "message": message, "data": data or {}}), http_code


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(APIError)
    def handle_api_error(err: APIError):
        try:
            app.logger_obj.error(f"APIError: {err.message}")
        except Exception:
            pass
        return _resp(err.message, status=False, data=err.data, http_code=err.status_code)

    @app.errorhandler(MySQLError)
    def handle_mysql_error(err: MySQLError):
        try:
            app.logger_obj.exception("MySQL error")
        except Exception:
            pass
        return _resp("Database error", status=False, data={}, http_code=500)

    @app.errorhandler(404)
    def handle_404(_):
        return _resp("Not found", status=False, data={}, http_code=404)

    @app.errorhandler(MethodNotAllowed)
    def handle_method_not_allowed(err: MethodNotAllowed):
        allowed = sorted(err.valid_methods or [])
        return _resp(
            "Method not allowed",
            status=False,
            data={"allowed_methods": allowed},
            http_code=405,
        )

    @app.errorhandler(Exception)
    def handle_exception(err: Exception):
        try:
            app.logger_obj.exception("Unhandled error")
        except Exception:
            pass
        return _resp("Internal server error", status=False, data={}, http_code=500)

