from __future__ import annotations

from flask import request

from database.mysql_connection import get_connection
from utils.jwt_manager import require_admin
from utils.response import ok, fail


class AdminController:
    @staticmethod
    def flag_user():
        admin_id = require_admin(request)
        body = request.get_json(silent=True) or {}
        user_id = body.get("user_id")
        reason = (body.get("reason") or "").strip()
        if user_id is None:
            return fail("user_id is required", http_code=400)
        if not reason:
            return fail("reason is required", http_code=400)
        try:
            user_id = int(user_id)
        except (TypeError, ValueError):
            return fail("user_id must be a number", http_code=400)

        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO admin_flags (admin_id, user_id, flag_type, reason)
                VALUES (%s, %s, 'user', %s)
                """,
                (admin_id, user_id, reason),
            )
            conn.commit()
            return ok("User flagged", {})
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

    @staticmethod
    def flag_task():
        admin_id = require_admin(request)
        body = request.get_json(silent=True) or {}
        task_id = body.get("task_id")
        reason = (body.get("reason") or "").strip()
        if task_id is None:
            return fail("task_id is required", http_code=400)
        if not reason:
            return fail("reason is required", http_code=400)
        try:
            task_id = int(task_id)
        except (TypeError, ValueError):
            return fail("task_id must be a number", http_code=400)

        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO admin_flags (admin_id, task_id, flag_type, reason)
                VALUES (%s, %s, 'task', %s)
                """,
                (admin_id, task_id, reason),
            )
            conn.commit()
            return ok("Task flagged", {})
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()
