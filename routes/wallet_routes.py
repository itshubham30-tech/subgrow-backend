from __future__ import annotations

from flask import Blueprint

from controllers.wallet_controller import WalletController

wallet_bp = Blueprint("wallet", __name__)


@wallet_bp.get("/history")
def history():
    return WalletController.history()
