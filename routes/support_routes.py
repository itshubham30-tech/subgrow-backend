from __future__ import annotations

from flask import Blueprint

from controllers.support_controller import SupportController
from utils.rate_limiter import limiter

support_bp = Blueprint("support", __name__)


@support_bp.post("/contact")
@limiter.limit("10 per hour")
def contact_support():
  return SupportController.contact_support()


@support_bp.post("/report")
@limiter.limit("10 per hour")
def report_problem():
  return SupportController.report_problem()

