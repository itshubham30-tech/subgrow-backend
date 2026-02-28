from __future__ import annotations

from flask import Blueprint

from controllers.admin_controller import AdminController
from utils.rate_limiter import limiter

admin_bp = Blueprint("admin", __name__)


@admin_bp.post("/flag-user")
@limiter.limit("30 per hour")
def flag_user():
    return AdminController.flag_user()


@admin_bp.post("/flag-task")
@limiter.limit("30 per hour")
def flag_task():
    return AdminController.flag_task()
