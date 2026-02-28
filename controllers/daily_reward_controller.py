from __future__ import annotations

from flask import request

from services.daily_reward_service import DailyRewardService
from utils.jwt_manager import require_auth
from utils.response import ok


class DailyRewardController:
    @staticmethod
    def status():
        """GET daily reward status. Logged-in users only. Server date used."""
        user_id = require_auth(request)
        data = DailyRewardService.get_status(user_id)
        return ok("Daily reward status", data)

    @staticmethod
    def claim():
        """POST claim daily reward. Returns new coin balance or error if already claimed."""
        user_id = require_auth(request)
        data = DailyRewardService.claim(user_id)
        return ok("Reward claimed", data)

    @staticmethod
    def claim_ad_bonus():
        """POST claim extra coins after watching rewarded ad. Once per day."""
        user_id = require_auth(request)
        data = DailyRewardService.claim_ad_bonus(user_id)
        return ok("Ad bonus claimed", data)
