from __future__ import annotations

import mysql.connector
from werkzeug.security import check_password_hash, generate_password_hash

from database.mysql_connection import get_connection
from utils.error_handler import APIError


class AuthService:
    @staticmethod
    def register_user(name: str, email: str, password: str) -> dict:
        email = (email or "").strip().lower()
        if not email or not password:
            raise APIError("Email and password are required", 400)

        password_hash = generate_password_hash(password)

        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT id FROM users WHERE email=%s LIMIT 1", (email,))
            existing = cur.fetchone()
            if existing:
                raise APIError("Email already registered", 409)

            # NOTE: this assumes the existing `users` table has (name,email,password_hash)
            # If your column names differ, adjust here without recreating the table.
            cur.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
                (name, email, password_hash),
            )
            user_id = cur.lastrowid
            conn.commit()
            return {"user_id": user_id}
        except mysql.connector.Error:
            conn.rollback()
            raise
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

    @staticmethod
    def login_user(email: str, password: str) -> dict:
        email = (email or "").strip().lower()
        if not email or not password:
            raise APIError("Email and password are required", 400)

        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(
                "SELECT id, name, email, password_hash FROM users WHERE email=%s LIMIT 1",
                (email,),
            )
            user = cur.fetchone()
            if not user:
                raise APIError("Invalid credentials", 401)
            if not check_password_hash(user.get("password_hash") or "", password):
                raise APIError("Invalid credentials", 401)

            return {"user": {"id": user["id"], "name": user.get("name"), "email": user.get("email")}}
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()
