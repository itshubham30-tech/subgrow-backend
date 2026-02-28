"""
Daily login reward: 5 coins per day, server-date only.
Uses users.last_login_reward and users.coins. All validation server-side.
"""
from __future__ import annotations

from datetime import date

import mysql.connector

from database.mysql_connection import get_connection
from utils.error_handler import APIError

DAILY_REWARD_COINS = 5
LOG_TYPE = "daily_login_reward"
AD_BONUS_COINS = 5
AD_BONUS_LOG_TYPE = "daily_ad_bonus"


class DailyRewardService:
    @staticmethod
    def get_status(user_id: int) -> dict:
        """Return whether user can claim today. Uses server date only."""
        today = date.today()
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(
                "SELECT last_login_reward FROM users WHERE id=%s LIMIT 1",
                (user_id,),
            )
            row = cur.fetchone()
            if not row:
                raise APIError("User not found", 404)
            last_claimed = row.get("last_login_reward")
            if last_claimed is not None and hasattr(last_claimed, "date"):
                last_claimed = last_claimed.date()
            can_claim = last_claimed != today
            return {
                "can_claim": can_claim,
                "reward": DAILY_REWARD_COINS if can_claim else 0,
            }
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

    @staticmethod
    def claim(user_id: int) -> dict:
        """
        Claim daily reward: add 5 coins, set last_login_reward = today.
        Uses transaction and row lock to prevent duplicate claims.
        """
        today = date.today()
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            # Lock row to prevent concurrent double-claim
            cur.execute(
                "SELECT id, coins, last_login_reward FROM users WHERE id=%s LIMIT 1 FOR UPDATE",
                (user_id,),
            )
            user = cur.fetchone()
            if not user:
                raise APIError("User not found", 404)

            last_claimed = user.get("last_login_reward")
            if last_claimed is not None:
                if hasattr(last_claimed, "date"):
                    last_claimed = last_claimed.date()
                if last_claimed == today:
                    raise APIError("Already claimed", 400)

            current_coins = int(user.get("coins") or 0)
            new_balance = current_coins + DAILY_REWARD_COINS

            cur.execute(
                "UPDATE users SET coins=%s, last_login_reward=%s WHERE id=%s",
                (new_balance, today, user_id),
            )
            cur.execute(
                "INSERT INTO wallet_logs (user_id, amount, type) VALUES (%s, %s, %s)",
                (user_id, DAILY_REWARD_COINS, LOG_TYPE),
            )
            conn.commit()
            return {"coins": new_balance, "reward": DAILY_REWARD_COINS}
        except APIError:
            conn.rollback()
            raise
        except mysql.connector.Error:
            conn.rollback()
            raise
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

    @staticmethod
    def claim_ad_bonus(user_id: int) -> dict:
        """
        Grant extra coins for watching a rewarded ad. Max once per day (server date).
        Checks wallet_logs for type daily_ad_bonus and today's date.
        """
        today = date.today()
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(
                """
                SELECT 1 FROM wallet_logs
                WHERE user_id=%s AND type=%s AND DATE(created_at)=%s
                LIMIT 1
                """,
                (user_id, AD_BONUS_LOG_TYPE, today),
            )
            if cur.fetchone():
                raise APIError("Ad bonus already claimed today", 400)

            cur.execute(
                "SELECT id, coins FROM users WHERE id=%s LIMIT 1 FOR UPDATE",
                (user_id,),
            )
            user = cur.fetchone()
            if not user:
                raise APIError("User not found", 404)

            current_coins = int(user.get("coins") or 0)
            new_balance = current_coins + AD_BONUS_COINS

            cur.execute("UPDATE users SET coins=%s WHERE id=%s", (new_balance, user_id))
            cur.execute(
                "INSERT INTO wallet_logs (user_id, amount, type) VALUES (%s, %s, %s)",
                (user_id, AD_BONUS_COINS, AD_BONUS_LOG_TYPE),
            )
            conn.commit()
            return {"coins": new_balance, "reward": AD_BONUS_COINS}
        except APIError:
            conn.rollback()
            raise
        except mysql.connector.Error:
            conn.rollback()
            raise
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()
