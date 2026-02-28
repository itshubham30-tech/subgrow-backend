from __future__ import annotations

import json
from typing import Any

import mysql.connector

from database.mysql_connection import get_connection


class AntiFraudService:
    @staticmethod
    def log_suspicious(
        *,
        user_id: int | None,
        event_type: str,
        details: dict[str, Any] | None = None,
        ip_address: str | None = None,
        device_id: str | None = None,
    ) -> None:
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO suspicious_activity (user_id, event_type, details, ip_address, device_id)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    event_type,
                    json.dumps(details or {}, ensure_ascii=True),
                    ip_address,
                    device_id,
                ),
            )
            conn.commit()
        except mysql.connector.Error:
            conn.rollback()
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()
