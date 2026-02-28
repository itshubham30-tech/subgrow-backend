from __future__ import annotations

from flask import Blueprint

from controllers.daily_reward_controller import DailyRewardController

daily_reward_bp = Blueprint("daily_reward", __name__)


@daily_reward_bp.get("/status")
def status():
    return DailyRewardController.status()


@daily_reward_bp.post("/claim")
def claim():
    return DailyRewardController.claim()


@daily_reward_bp.post("/claim-ad-bonus")
def claim_ad_bonus():
    return DailyRewardController.claim_ad_bonus()
