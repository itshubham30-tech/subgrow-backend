from __future__ import annotations

from flask import Blueprint

from controllers.user_controller import UserController
from controllers.wallet_controller import WalletController
from utils.rate_limiter import limiter

user_bp = Blueprint("users", __name__)


@user_bp.get("/me")
def me():
    return UserController.me()


@user_bp.patch("/me")
def update_profile():
    return UserController.update_profile()


@user_bp.post("/wallet/add")
@limiter.limit("5 per hour")
def wallet_add():
    return WalletController.add_coins()


@user_bp.post("/upload-profile")
def upload_profile_image():
    return UserController.upload_profile_image()


@user_bp.get("/daily-stats")
def daily_stats():
    return UserController.daily_stats()

@user_bp.post("/report")
@limiter.limit("10 per hour")
def report_user():
    return UserController.report_user()


@user_bp.delete("/me")
@limiter.limit("2 per hour")
def delete_me():
    return UserController.delete_me()

