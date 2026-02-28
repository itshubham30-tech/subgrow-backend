"""
Coin economy engine:
- completeTask: add coins + wallet_log(type=task_reward)
- createPromotion: deduct coins + wallet_log(type=promotion_spend)
"""
from __future__ import annotations

from services.wallet_service import WalletService


class CoinService:
    @staticmethod
    def on_task_reward(user_id: int, coins: int) -> dict:
        """Add coins to user and log task_reward."""
        return WalletService.add_coins(user_id=user_id, coins=coins, log_type="task_reward")

    @staticmethod
    def on_promotion_spend(user_id: int, coins: int) -> dict:
        """Deduct coins and log promotion_spend."""
        return WalletService.deduct_coins(user_id=user_id, coins=coins, log_type="promotion_spend")
