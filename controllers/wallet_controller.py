from __future__ import annotations

from flask import request

from services.wallet_service import WalletService
from utils.jwt_manager import require_auth, require_admin
from utils.response import ok


class WalletController:
    @staticmethod
    def history():
        user_id = require_auth(request)
        items = WalletService.get_history(user_id)
        return ok("Wallet history", items)

    @staticmethod
    def add_coins():
        user_id = require_admin(request)
        body = request.get_json(silent=True) or {}
        coins = int(body.get("coins") or 0)
        reason = (body.get("reason") or "MANUAL_ADJUST").strip()
        res = WalletService.add_coins(user_id=user_id, coins=coins, log_type=reason)
        return ok("Wallet updated", res)
