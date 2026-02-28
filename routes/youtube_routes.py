from __future__ import annotations

from flask import Blueprint

from controllers.youtube_controller import YouTubeController

youtube_bp = Blueprint("youtube", __name__)


@youtube_bp.post("/verify-subscription")
def verify_subscription():
    return YouTubeController.verify_subscription()
