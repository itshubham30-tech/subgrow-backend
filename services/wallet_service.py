from __future__ import annotations

import mysql.connector

from database.mysql_connection import get_connection
from utils.error_handler import APIError


class WalletService:
    @staticmethod
    def add_coins(*, user_id: int, coins: int, log_type: str) -> dict:
        coins = int(coins or 0)
        if coins <= 0:
            raise APIError("Coins must be > 0", 400)

        conn = get_connection()
        try:
            conn.start_transaction()
            cur = conn.cursor(dictionary=True)

            # Lock row to avoid race conditions
            cur.execute("SELECT id, coins FROM users WHERE id=%s AND deleted_at IS NULL LIMIT 1 FOR UPDATE", (user_id,))
            user = cur.fetchone()
            if not user:
                raise APIError("User not found", 404)

            cur.execute("UPDATE users SET coins = coins + %s WHERE id=%s", (coins, user_id))
            cur.execute("SELECT coins FROM users WHERE id=%s", (user_id,))
            new_balance = int((cur.fetchone() or {}).get("coins") or 0)

            cur.execute(
                """
                INSERT INTO wallet_logs (user_id, amount, type)
                VALUES (%s, %s, %s)
                """,
                (user_id, coins, log_type),
            )

            conn.commit()
            return {"coins": new_balance, "added": coins}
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
    def deduct_coins(*, user_id: int, coins: int, log_type: str) -> dict:
        """Deduct coins (e.g. promotion_spend) and log."""
        coins = int(coins or 0)
        if coins <= 0:
            raise APIError("Coins must be > 0", 400)
        conn = get_connection()
        try:
            conn.start_transaction()
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT id, coins FROM users WHERE id=%s AND deleted_at IS NULL LIMIT 1 FOR UPDATE", (user_id,))
            user = cur.fetchone()
            if not user:
                raise APIError("User not found", 404)

            cur.execute(
                "UPDATE users SET coins = coins - %s WHERE id=%s AND coins >= %s",
                (coins, user_id, coins),
            )
            if cur.rowcount == 0:
                raise APIError("Not enough coins", 400)

            cur.execute("SELECT coins FROM users WHERE id=%s", (user_id,))
            new_balance = int((cur.fetchone() or {}).get("coins") or 0)

            cur.execute(
                "INSERT INTO wallet_logs (user_id, amount, type) VALUES (%s, %s, %s)",
                (user_id, -coins, log_type),
            )
            conn.commit()
            return {"coins": new_balance, "deducted": coins}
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
    def get_history(user_id: int, limit: int = 20) -> list[dict]:
        """Live wallet activity: last 20 logs, ordered by created_at DESC."""
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(
                """
                SELECT type, amount, created_at FROM wallet_logs
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (user_id, limit),
            )
            rows = cur.fetchall() or []
            return [{"type": r.get("type") or "unknown", "amount": int(r.get("amount") or 0)} for r in rows]
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()
