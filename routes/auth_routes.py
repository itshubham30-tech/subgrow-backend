from __future__ import annotations

from flask import Blueprint

from controllers.auth_controller import AuthController
from utils.rate_limiter import limiter

auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/register")
@limiter.limit("5 per minute")
def register():
    return AuthController.register()


@auth_bp.post("/login")
@limiter.limit("10 per minute")
def login():
    return AuthController.login()


@auth_bp.post("/google")
@limiter.limit("10 per minute")
def login_google():
    return AuthController.login_google()


@auth_bp.post("/logout")
def logout():
    return AuthController.logout()


@auth_bp.post("/forgot-password")
@limiter.limit("5 per hour")
def forgot_password():
    return AuthController.forgot_password()


@auth_bp.post("/reset-password")
@limiter.limit("5 per hour")
def reset_password():
    return AuthController.reset_password()

