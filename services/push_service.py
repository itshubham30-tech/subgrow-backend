from __future__ import annotations

import json
from typing import Any

import requests

from config import config
from utils.error_handler import APIError


class PushService:
    """Simple wrapper around Firebase Cloud Messaging HTTP v1 legacy API."""

    FCM_URL = "https://fcm.googleapis.com/fcm/send"

    @staticmethod
    def _send(payload: dict[str, Any]) -> None:
        if not getattr(config, "FCM_SERVER_KEY", ""):
            # No key configured (likely local dev) — skip sending.
            return

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"key={config.FCM_SERVER_KEY}",
        }
        resp = requests.post(
            PushService.FCM_URL,
            headers=headers,
            data=json.dumps(payload),
            timeout=5,
        )
        if resp.status_code >= 400:
            raise APIError(f"FCM send failed: {resp.text}", 500)

    @staticmethod
    def send_to_topic(topic: str, title: str, body: str, data: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {
            "to": f"/topics/{topic}",
            "notification": {
                "title": title,
                "body": body,
            },
            "data": data or {},
        }
        PushService._send(payload)

