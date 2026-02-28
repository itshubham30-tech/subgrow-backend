from __future__ import annotations

import math
import logging
from urllib.parse import urlparse
from typing import Any

import mysql.connector

from database.mysql_connection import get_connection
from services.coin_service import CoinService
from services.anti_fraud_service import AntiFraudService
from services.push_service import PushService
from config import config
from utils.error_handler import APIError

logger = logging.getLogger("Creator Promotion App API")

# Allowed social media domains for promotion links (YouTube, Instagram, others)
ALLOWED_PROMOTION_DOMAINS = frozenset([
    "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be",
    "instagram.com", "www.instagram.com",
    "facebook.com", "www.facebook.com", "fb.com", "m.facebook.com",
    "twitter.com", "www.twitter.com", "x.com", "www.x.com",
    "tiktok.com", "www.tiktok.com", "vm.tiktok.com",
    "snapchat.com", "www.snapchat.com",
    "linkedin.com", "www.linkedin.com",
    "twitch.tv", "www.twitch.tv",
    "discord.gg", "discord.com", "www.discord.com",
    "telegram.me", "t.me",
    "reddit.com", "www.reddit.com",
    "pinterest.com", "www.pinterest.com",
    "threads.net", "www.threads.net",
])


def _is_valid_social_media_link(link: str) -> bool:
    """Return True if link is from YouTube, Instagram, or other allowed social media."""
    link = (link or "").strip().lower()
    if not link:
        return False
    if not link.startswith(("http://", "https://")):
        link = "https://" + link
    try:
        parsed = urlparse(link)
        host = (parsed.netloc or "").strip().lower()
        if not host:
            return False
        # Remove port if present
        host = host.split(":")[0]
        return host in ALLOWED_PROMOTION_DOMAINS
    except Exception:
        return False


class TaskService:
    MIN_PROMOTION_BALANCE = 50
    PROMOTION_COST = 50  # Fixed cost to create a promotion (creator pays this)
    REWARD_PER_SUBSCRIBE = 10  # Fixed 10 coins for every task completer

    @staticmethod
    def create_task(*, user_id: int, target_link: str) -> dict[str, Any]:
        """Create promotion: creator pays fixed 50 coins. Completers always get 10 coins."""
        target_link = (target_link or "").strip()
        if not target_link:
            raise APIError("target_link is required", 400)
        if not _is_valid_social_media_link(target_link):
            raise APIError(
                "Only YouTube, Instagram, Facebook, Twitter/X, TikTok, Snapchat, LinkedIn, Twitch, "
                "Discord, Telegram, Reddit, Pinterest, or Threads links are allowed",
                400,
            )
        # Enforce minimum 50 coins balance for promoting own channel
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True, buffered=True)
            cur.execute("SELECT coins FROM users WHERE id=%s AND deleted_at IS NULL LIMIT 1", (user_id,))
            user = cur.fetchone()
            if user:
                balance = int(user.get("coins") or 0)
                if balance < TaskService.MIN_PROMOTION_BALANCE:
                    raise APIError(
                        f"Minimum {TaskService.MIN_PROMOTION_BALANCE} coins required to promote your channel",
                        400,
                    )
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()
        wallet = CoinService.on_promotion_spend(user_id=user_id, coins=TaskService.PROMOTION_COST)
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True, buffered=True)
            cur.execute(
                """
                INSERT INTO tasks (creator_id, target_link, reward, status, remaining_views)
                VALUES (%s, %s, %s, 'active', 0)
                """,
                (user_id, target_link, TaskService.REWARD_PER_SUBSCRIBE),
            )
            task_id = cur.lastrowid
            conn.commit()

            # Broadcast to all app users that a new promotion is available.
            try:
                PushService.send_to_topic(
                    "all_users",
                    "New promotion available",
                    "A new promotion task is live. Open SubGrow to earn coins!",
                    data={"task_id": task_id},
                )
            except Exception:
                # Push failures shouldn't break task creation.
                logger.exception("Failed to send FCM push for new promotion")

            return {
                "id": task_id,
                "target_link": target_link,
                "coins_remaining": wallet["coins"],
            }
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
    def delete_task(*, user_id: int, task_id: int) -> None:
        """Delete a task. Only the creator can delete their own task."""
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True, buffered=True)
            cur.execute(
                "SELECT task_id, creator_id FROM tasks WHERE task_id=%s LIMIT 1",
                (task_id,),
            )
            task = cur.fetchone()
            if not task:
                raise APIError("Task not found", 404)
            if int(task.get("creator_id") or 0) != user_id:
                raise APIError("You can only delete your own tasks", 403)
            cur.execute("DELETE FROM tasks WHERE task_id=%s AND creator_id=%s", (task_id, user_id))
            conn.commit()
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
    def fetch_my_promotions(user_id: int) -> list[dict[str, Any]]:
        """Return tasks created by this user (for "My Promotions" section)."""
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True, buffered=True)
            cur.execute(
                """
                SELECT t.task_id, t.creator_id, t.target_link, t.reward, t.remaining_views, t.status, t.created_at,
                       u.name AS creator_name,
                       CASE WHEN u.profile_image IS NOT NULL AND u.profile_image != '' THEN u.profile_image ELSE u.profile_picture END AS creator_image,
                       (SELECT COUNT(*) FROM task_history th WHERE th.task_id = t.task_id AND th.completed_at IS NOT NULL) AS completion_count
                FROM tasks t
                LEFT JOIN users u ON u.id = t.creator_id AND u.deleted_at IS NULL
                WHERE t.creator_id = %s
                ORDER BY t.task_id DESC
                """,
                (user_id,),
            )
            raw = cur.fetchall() or []
            result = []
            for r in raw:
                creator_image = r.get("creator_image")
                # Convert empty string or None to None
                if not creator_image or creator_image == "":
                    creator_image = None
                result.append({
                    "id": r.get("task_id"),
                    "title": f"Creator task #{r.get('task_id')}",
                    "description": "Your promotion.",
                    "url": r.get("target_link"),
                    "reward_coins": r.get("reward") or 0,
                    "remaining_views": r.get("remaining_views"),
                    "status": r.get("status"),
                    "created_at": r.get("created_at").isoformat() if r.get("created_at") else None,
                    "creator_image": creator_image,
                    "creator_name": r.get("creator_name") or "Creator",
                    "completion_count": int(r.get("completion_count") or 0),
                })
            if result:
                logger.debug("fetch_my_promotions returned %s items", len(result))
            return result
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

    @staticmethod
    def fetch_tasks(
        page: int,
        limit: int,
        creator_id_exclude: int | None = None,
        user_id_exclude_completed: int | None = None,
    ) -> dict[str, Any]:
        """Smart rotation: exclude creator's own tasks and tasks user already completed, order by task_id DESC."""
        page = max(1, int(page or 1))
        limit = min(50, max(1, int(limit or 10)))
        offset = (page - 1) * limit

        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True, buffered=True)
            where = "t.status = 'active'"
            params_count: list = []
            if creator_id_exclude is not None:
                where += " AND t.creator_id != %s"
                params_count.append(creator_id_exclude)
            if user_id_exclude_completed is not None:
                # Exclude tasks where user has completed (completed_at IS NOT NULL indicates completion)
                where += " AND NOT EXISTS (SELECT 1 FROM task_history th WHERE th.task_id = t.task_id AND th.user_id = %s AND th.completed_at IS NOT NULL)"
                params_count.append(user_id_exclude_completed)
            params_count = tuple(params_count)
            params_list = params_count + (limit, offset)

            cur.execute(
                "SELECT COUNT(*) AS cnt FROM tasks t WHERE " + where,
                params_count,
            )
            total = int((cur.fetchone() or {}).get("cnt") or 0)

            # Order by task_id (newest first)
            order = "ORDER BY t.task_id DESC LIMIT %s OFFSET %s"
            cur.execute(
                f"""
                SELECT t.task_id, t.creator_id, t.target_link, t.reward, t.remaining_views, t.status, t.created_at,
                       u.name AS creator_name,
                       CASE WHEN u.profile_image IS NOT NULL AND u.profile_image != '' THEN u.profile_image ELSE u.profile_picture END AS creator_image
                FROM tasks t
                LEFT JOIN users u ON u.id = t.creator_id AND u.deleted_at IS NULL
                WHERE {where}
                {order}
                """,
                params_list,
            )
            raw_rows = cur.fetchall() or []

            rows: list[dict[str, Any]] = []
            for r in raw_rows:
                creator_image = r.get("creator_image")
                # Convert empty string or None to None for consistency
                if not creator_image or creator_image == "":
                    creator_image = None
                rows.append(
                    {
                        "id": r.get("task_id"),
                        "title": f"Creator task #{r.get('task_id')}",
                        "description": "Complete this action on the creator profile.",
                        "url": r.get("target_link"),
                        "reward_coins": r.get("reward") or 0,
                        "remaining_views": r.get("remaining_views"),
                        "status": r.get("status"),
                        "created_at": r.get("created_at").isoformat() if r.get("created_at") else None,
                        "creator_image": creator_image,
                        "creator_name": r.get("creator_name") or "Creator",
                    }
                )
            if rows:
                logger.debug("fetch_tasks returned %s items", len(rows))

            return {
                "items": rows,
                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total": total,
                    "pages": int(math.ceil(total / limit)) if limit else 0,
                },
            }
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

    @staticmethod
    def is_task_completed(*, user_id: int, task_id: int) -> bool:
        """Check if a specific task is completed by the user."""
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True, buffered=True)
            cur.execute(
                """
                SELECT id FROM task_history
                WHERE user_id=%s AND task_id=%s AND status='completed' AND completed_at IS NOT NULL
                LIMIT 1
                """,
                (user_id, task_id),
            )
            result = cur.fetchone()
            return result is not None
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

    @staticmethod
    def complete_task(
        *,
        user_id: int,
        task_id: int,
        device_id: str,
        ip_address: str,
    ) -> dict[str, Any]:
        if not device_id:
            raise APIError("device_id is required", 400)
        if not ip_address:
            raise APIError("ip_address is required", 400)

        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True, buffered=True)

            # Prevent duplicates per (user, task) or (ip, task) ever
            cur.execute(
                """
                SELECT id FROM task_history
                WHERE task_id=%s AND (user_id=%s OR ip_address=%s)
                LIMIT 1
                """,
                (task_id, user_id, ip_address),
            )
            if cur.fetchone():
                raise APIError("Task already completed on this account/device", 409)

            cur.execute("SELECT id, device_id FROM users WHERE id=%s AND deleted_at IS NULL LIMIT 1", (user_id,))
            user = cur.fetchone()
            if not user:
                raise APIError("User not found", 404)
            if device_id:
                existing_device = (user.get("device_id") or "").strip()
                if existing_device and existing_device != device_id:
                    AntiFraudService.log_suspicious(
                        user_id=user_id,
                        event_type="device_mismatch",
                        details={"existing_device": existing_device, "attempt_device": device_id},
                        ip_address=ip_address,
                        device_id=device_id,
                    )
                    raise APIError("Device mismatch detected", 403)
                cur.execute(
                    "SELECT id FROM users WHERE device_id=%s AND id!=%s AND deleted_at IS NULL",
                    (device_id, user_id),
                )
                if cur.fetchone():
                    AntiFraudService.log_suspicious(
                        user_id=user_id,
                        event_type="device_reuse",
                        details={"device_id": device_id},
                        ip_address=ip_address,
                        device_id=device_id,
                    )
                    raise APIError("This device is already linked to another account", 403)
                if not existing_device:
                    cur.execute("UPDATE users SET device_id=%s WHERE id=%s", (device_id, user_id))

            cur.execute("SELECT * FROM tasks WHERE task_id=%s LIMIT 1", (task_id,))
            task = cur.fetchone()
            if not task:
                raise APIError("Task not found", 404)

            # Cooldown check (limit rapid consecutive completions)
            if config.TASK_COOLDOWN_SECONDS > 0:
                cur.execute(
                    """
                    SELECT completed_at FROM task_history
                    WHERE user_id=%s AND status='completed'
                    ORDER BY completed_at DESC
                    LIMIT 1
                    """,
                    (user_id,),
                )
                last = cur.fetchone()
                if last and last.get("completed_at"):
                    from datetime import datetime, timezone
                    delta = datetime.now(timezone.utc) - last["completed_at"].replace(tzinfo=timezone.utc)
                    if delta.total_seconds() < config.TASK_COOLDOWN_SECONDS:
                        raise APIError("Please wait before completing another task", 429)

            # Fixed 10 coins per subscribe for all users
            reward_coins = TaskService.REWARD_PER_SUBSCRIBE

            from datetime import datetime
            cur.execute(
                """
                INSERT INTO task_history (user_id, task_id, ip_address, duration, status, completed_at, device_id)
                VALUES (%s, %s, %s, %s, 'completed', %s, %s)
                """,
                (user_id, task_id, ip_address, 15, datetime.utcnow(), device_id),
            )
            conn.commit()
            return {"task": task, "reward_coins": reward_coins}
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
    def start_task(*, user_id: int, task_id: int) -> dict[str, Any]:
        """Start a task - create task_history record with started_at. Return youtube_url, watch_seconds, reward_coins."""
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True, buffered=True)
            
            # Fetch task for url and reward
            cur.execute(
                "SELECT task_id, target_link, reward FROM tasks WHERE task_id=%s AND status='active' LIMIT 1",
                (task_id,),
            )
            task = cur.fetchone()
            if not task:
                raise APIError("Task not found or inactive", 404)
            
            youtube_url = (task.get("target_link") or "").strip()
            reward_coins = int(task.get("reward") or 0)
            watch_seconds = 20  # timer-based; no DOM scraping
            
            # Check if already started/completed
            cur.execute(
                "SELECT id, status FROM task_history WHERE user_id=%s AND task_id=%s LIMIT 1",
                (user_id, task_id),
            )
            existing = cur.fetchone()
            if existing:
                status = existing.get("status", "pending")
                if status == "completed":
                    raise APIError("Task already completed", 409)
                return {
                    "task_history_id": existing["id"],
                    "status": status,
                    "youtube_url": youtube_url,
                    "watch_seconds": watch_seconds,
                    "reward_coins": reward_coins,
                }
            
            from datetime import datetime
            cur.execute(
                """
                INSERT INTO task_history (user_id, task_id, status, started_at)
                VALUES (%s, %s, 'started', %s)
                """,
                (user_id, task_id, datetime.utcnow()),
            )
            task_history_id = cur.lastrowid
            conn.commit()
            
            return {
                "task_history_id": task_history_id,
                "status": "started",
                "youtube_url": youtube_url,
                "watch_seconds": watch_seconds,
                "reward_coins": reward_coins,
            }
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
    def complete_task_with_watch_time(
        *,
        user_id: int,
        task_id: int,
        watch_time_seconds: int,
        device_id: str | None = None,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        """Complete task with watch_time verification - requires >= 20 seconds."""
        MIN_WATCH_TIME = 20
        
        if watch_time_seconds < MIN_WATCH_TIME:
            raise APIError(f"Watch time must be at least {MIN_WATCH_TIME} seconds", 400)
        
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True, buffered=True)

            # Device binding (if provided). We still log suspicious activity,
            # but we no longer block task completion if the same device is used
            # across multiple accounts.
            if device_id:
                cur.execute(
                    "SELECT id, device_id FROM users WHERE id=%s AND deleted_at IS NULL LIMIT 1",
                    (user_id,),
                )
                user = cur.fetchone()
                if not user:
                    raise APIError("User not found", 404)

                existing_device = (user.get("device_id") or "").strip()
                if existing_device and existing_device != device_id:
                    AntiFraudService.log_suspicious(
                        user_id=user_id,
                        event_type="device_mismatch",
                        details={"existing_device": existing_device, "attempt_device": device_id},
                        ip_address=ip_address,
                        device_id=device_id,
                    )
                    # Do not block; simply avoid rebinding device here.
                else:
                    cur.execute(
                        "SELECT id FROM users WHERE device_id=%s AND id!=%s AND deleted_at IS NULL",
                        (device_id, user_id),
                    )
                    other_user = cur.fetchone()
                    if other_user:
                        # Log suspicious reuse but allow completion to proceed.
                        # other_user is a dict (dictionary=True cursor), so read its "id" key safely.
                        other_user_id = other_user.get("id") if isinstance(other_user, dict) else None
                        AntiFraudService.log_suspicious(
                            user_id=user_id,
                            event_type="device_reuse",
                            details={"device_id": device_id, "other_user_id": other_user_id},
                            ip_address=ip_address,
                            device_id=device_id,
                        )
                        # Do not reassign device_id; keep existing binding.
                    elif not existing_device:
                        # First time binding this device to user.
                        cur.execute(
                            "UPDATE users SET device_id=%s WHERE id=%s",
                            (device_id, user_id),
                        )
            
            # Check if task exists and is active
            cur.execute(
                "SELECT task_id, reward, creator_id FROM tasks WHERE task_id=%s AND status='active' LIMIT 1",
                (task_id,),
            )
            task = cur.fetchone()
            if not task:
                raise APIError("Task not found or inactive", 404)

            # Cooldown check (limit rapid consecutive completions)
            if config.TASK_COOLDOWN_SECONDS > 0:
                cur.execute(
                    """
                    SELECT completed_at FROM task_history
                    WHERE user_id=%s AND status='completed'
                    ORDER BY completed_at DESC
                    LIMIT 1
                    """,
                    (user_id,),
                )
                last = cur.fetchone()
                if last and last.get("completed_at"):
                    from datetime import datetime, timezone
                    delta = datetime.now(timezone.utc) - last["completed_at"].replace(tzinfo=timezone.utc)
                    if delta.total_seconds() < config.TASK_COOLDOWN_SECONDS:
                        raise APIError("Please wait before completing another task", 429)
            
            # Check if already completed
            cur.execute(
                "SELECT id, status FROM task_history WHERE user_id=%s AND task_id=%s LIMIT 1",
                (user_id, task_id),
            )
            existing = cur.fetchone()
            if existing and existing.get("status") == "completed":
                raise APIError("Task already completed", 409)
            
            # Update or create task_history
            from datetime import datetime
            if existing:
                # Update existing record
                cur.execute(
                    """
                    UPDATE task_history
                    SET status='completed', completed_at=%s, watch_time_seconds=%s, device_id=%s
                    WHERE id=%s
                    """,
                    (datetime.utcnow(), watch_time_seconds, device_id, existing["id"]),
                )
            else:
                # Create new record (shouldn't happen if start_task was called, but handle it)
                cur.execute(
                    """
                    INSERT INTO task_history (user_id, task_id, status, started_at, completed_at, watch_time_seconds, device_id)
                    VALUES (%s, %s, 'completed', %s, %s, %s, %s)
                    """,
                    (user_id, task_id, datetime.utcnow(), datetime.utcnow(), watch_time_seconds, device_id),
                )
            
            # Update daily_stats
            today = datetime.utcnow().date()
            cur.execute(
                """
                INSERT INTO daily_stats (user_id, date, tasks_completed_today, coins_earned_today)
                VALUES (%s, %s, 1, %s)
                ON DUPLICATE KEY UPDATE
                    tasks_completed_today = tasks_completed_today + 1,
                    coins_earned_today = coins_earned_today + %s
                """,
                (user_id, today, TaskService.REWARD_PER_SUBSCRIBE, TaskService.REWARD_PER_SUBSCRIBE),
            )
            
            conn.commit()

            # Notify creator (if any) that someone completed their promotion.
            creator_id = task.get("creator_id")
            if creator_id:
                try:
                    PushService.send_to_topic(
                        f"user_{creator_id}",
                        "Promotion completed",
                        "Someone just completed your promotion task.",
                        data={"task_id": task_id},
                    )
                except Exception:
                    logger.exception("Failed to send FCM push for task completion")

            return {"task": task, "reward_coins": TaskService.REWARD_PER_SUBSCRIBE}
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
    def fetch_completed_tasks(user_id: int, page: int = 1, limit: int = 10) -> dict[str, Any]:
        """Fetch completed tasks for a user - shows tasks they have completed."""
        page = max(1, int(page or 1))
        limit = min(50, max(1, int(limit or 10)))
        offset = (page - 1) * limit

        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True, buffered=True)
            
            # Count total completed tasks
            cur.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM task_history th
                INNER JOIN tasks t ON th.task_id = t.task_id
                WHERE th.user_id = %s AND th.status = 'completed'
                """,
                (user_id,),
            )
            total = int((cur.fetchone() or {}).get("cnt") or 0)

            # Fetch completed tasks with pagination
            cur.execute(
                """
                SELECT 
                    th.id AS history_id,
                    th.task_id,
                    th.completed_at,
                    th.watch_time_seconds,
                    t.target_link,
                    t.reward,
                    t.created_at AS task_created_at
                FROM task_history th
                INNER JOIN tasks t ON th.task_id = t.task_id
                WHERE th.user_id = %s AND th.status = 'completed'
                ORDER BY th.completed_at DESC
                LIMIT %s OFFSET %s
                """,
                (user_id, limit, offset),
            )
            raw_rows = cur.fetchall() or []

            rows: list[dict[str, Any]] = []
            for r in raw_rows:
                rows.append(
                    {
                        "id": r.get("task_id"),
                        "history_id": r.get("history_id"),
                        "title": f"Completed Task #{r.get('task_id')}",
                        "description": "Task you completed successfully.",
                        "url": r.get("target_link"),
                        "reward_coins": r.get("reward") or 0,
                        "completed_at": r.get("completed_at").isoformat() if r.get("completed_at") else None,
                        "watch_time_seconds": r.get("watch_time_seconds"),
                        "task_created_at": r.get("task_created_at").isoformat() if r.get("task_created_at") else None,
                    }
                )

            return {
                "items": rows,
                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total": total,
                    "pages": int(math.ceil(total / limit)) if limit else 0,
                },
            }
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

    @staticmethod
    def is_task_completed(*, user_id: int, task_id: int) -> bool:
        """Check if a specific task is completed by the user."""
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True, buffered=True)
            cur.execute(
                """
                SELECT id FROM task_history
                WHERE user_id=%s AND task_id=%s AND status='completed' AND completed_at IS NOT NULL
                LIMIT 1
                """,
                (user_id, task_id),
            )
            result = cur.fetchone()
            return result is not None
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()
