from __future__ import annotations

import os
import secrets
from pathlib import Path

import mysql.connector
from mysql.connector.errors import ProgrammingError
from werkzeug.utils import secure_filename

from database.mysql_connection import get_connection
from utils.error_handler import APIError
from utils.passwords import hash_password

# One-time test coins for users with 0 balance (for testing)
TEST_COINS_GRANT = 100


def _level_from_coins(coins: int) -> str:
    """Creator level: Beginner < 100, Creator 100-500, Pro > 500."""
    if coins > 500:
        return "Pro"
    if coins >= 100:
        return "Creator"
    return "Beginner"


class UserService:
    UPLOAD_FOLDER = Path("uploads/profiles")
    
    @staticmethod
    def _ensure_upload_folder():
        """Ensure uploads/profiles directory exists."""
        UserService.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
    
    @staticmethod
    def get_profile(user_id: int) -> dict:
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            # Try to get profile_image (URL) first, fallback to profile_picture (base64)
            try:
                cur.execute(
                    "SELECT id, name, email, coins, profile_image, profile_picture FROM users WHERE id=%s AND deleted_at IS NULL LIMIT 1",
                    (user_id,),
                )
            except ProgrammingError as e:
                if "Unknown column" in str(e):
                    # Try adding profile_image column if missing
                    try:
                        if "profile_image" in str(e):
                            cur.execute("ALTER TABLE users ADD COLUMN profile_image VARCHAR(500) NULL")
                            conn.commit()
                        if "profile_picture" in str(e):
                            cur.execute("ALTER TABLE users ADD COLUMN profile_picture MEDIUMTEXT NULL")
                            conn.commit()
                        cur.execute(
                            "SELECT id, name, email, coins, profile_image, profile_picture FROM users WHERE id=%s AND deleted_at IS NULL LIMIT 1",
                            (user_id,),
                        )
                    except Exception:
                        conn.rollback()
                        # Fallback to basic query
                        cur.execute(
                            "SELECT id, name, email, coins FROM users WHERE id=%s AND deleted_at IS NULL LIMIT 1",
                            (user_id,),
                        )
                else:
                    raise
            user = cur.fetchone()
            if not user:
                raise APIError("User not found", 404)
            coins = int(user.get("coins") or 0)
            
            # Priority: profile_image (URL) > profile_picture (base64) > None
            profile_image = user.get("profile_image")
            profile_picture = user.get("profile_picture")
            
            # Use profile_image URL if available, otherwise fallback to profile_picture base64
            final_image = profile_image if profile_image else profile_picture
            
            # Skip corrupt/oversized base64 data
            if final_image and isinstance(final_image, str) and len(final_image) > 500_000:
                final_image = None

            return {
                "id": user["id"],
                "name": user.get("name") or "Creator",
                "coins": coins,
                "level": _level_from_coins(coins),
                "profile_image": final_image,  # Can be URL or base64 (for backward compatibility)
            }
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

    @staticmethod
    def update_profile(
        user_id: int,
        name: str | None = None,
        profile_picture: str | None = None,
    ) -> dict:
        """Update user profile (name, profile_picture base64)."""
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT id, name FROM users WHERE id=%s AND deleted_at IS NULL LIMIT 1", (user_id,))
            user = cur.fetchone()
            if not user:
                raise APIError("User not found", 404)
            if name is not None and isinstance(name, str):
                name_val = (name or "").strip() or (user.get("name") or "Creator")
                cur.execute("UPDATE users SET name=%s WHERE id=%s AND deleted_at IS NULL", (name_val, user_id))
            if profile_picture is not None:
                # Only save non-empty base64; empty string = do not overwrite
                val = None
                if isinstance(profile_picture, str) and profile_picture.strip():
                    if len(profile_picture) < 500_000:
                        val = profile_picture
                try:
                    cur.execute("UPDATE users SET profile_picture=%s WHERE id=%s AND deleted_at IS NULL", (val, user_id))
                except ProgrammingError as e:
                    if "Unknown column 'profile_picture'" in str(e):
                        # Auto-apply migration so profile photo works without manual DB setup
                        cur.execute("ALTER TABLE users ADD COLUMN profile_picture MEDIUMTEXT NULL")
                        conn.commit()
                        cur.execute("UPDATE users SET profile_picture=%s WHERE id=%s AND deleted_at IS NULL", (val, user_id))
                    else:
                        raise
            conn.commit()
            data = UserService.get_profile(user_id)
            return data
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
    def upload_profile_image(user_id: int, file, file_ext: str) -> dict:
        """Upload profile image file and save URL to database."""
        UserService._ensure_upload_folder()
        
        # Generate unique filename
        filename = f"{user_id}_{secrets.token_urlsafe(16)}.{file_ext}"
        filepath = UserService.UPLOAD_FOLDER / secure_filename(filename)
        
        # Save file
        file.save(str(filepath))
        
        # Generate URL path (relative to API base)
        image_url = f"/uploads/profiles/{filename}"
        
        # Update database
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            try:
                cur.execute(
                    "UPDATE users SET profile_image=%s WHERE id=%s AND deleted_at IS NULL",
                    (image_url, user_id),
                )
            except ProgrammingError as e:
                if "Unknown column 'profile_image'" in str(e):
                    # Auto-add column if missing
                    cur.execute("ALTER TABLE users ADD COLUMN profile_image VARCHAR(500) NULL")
                    conn.commit()
                    cur.execute(
                        "UPDATE users SET profile_image=%s WHERE id=%s AND deleted_at IS NULL",
                        (image_url, user_id),
                    )
                else:
                    raise
            conn.commit()
            
            # Return updated profile
            return UserService.get_profile(user_id)
        except mysql.connector.Error:
            conn.rollback()
            # Clean up file if DB update fails
            try:
                if filepath.exists():
                    filepath.unlink()
            except Exception:
                pass
            raise
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

    @staticmethod
    def get_daily_stats(user_id: int) -> dict:
        """Get today's stats: tasks completed and coins earned."""
        from datetime import datetime, date
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            today = date.today()
            
            # Get or create daily_stats record
            cur.execute(
                """
                SELECT tasks_completed_today, coins_earned_today
                FROM daily_stats
                WHERE user_id=%s AND date=%s
                LIMIT 1
                """,
                (user_id, today),
            )
            stats = cur.fetchone()
            
            if stats:
                return {
                    "tasks_completed_today": int(stats.get("tasks_completed_today") or 0),
                    "coins_earned_today": int(stats.get("coins_earned_today") or 0),
                    "date": today.isoformat(),
                }
            else:
                # Return zeros if no record exists
                return {
                    "tasks_completed_today": 0,
                    "coins_earned_today": 0,
                    "date": today.isoformat(),
                }
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

    @staticmethod
    def delete_account(user_id: int) -> None:
        """
        Soft-delete a user and remove associated data.

        NOTE: Some tables may already be configured with ON DELETE CASCADE;
        we still explicitly delete common related rows for safety/compatibility.
        """
        conn = get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            # Lock user row to avoid concurrent updates while deleting
            cur.execute("SELECT id, email FROM users WHERE id=%s AND deleted_at IS NULL LIMIT 1 FOR UPDATE", (user_id,))
            user = cur.fetchone()
            if not user:
                raise APIError("User not found", 404)

            email = (user.get("email") or "").strip()
            if email:
                cur.execute("DELETE FROM password_reset_tokens WHERE email=%s", (email,))

            # Remove wallet history
            try:
                cur.execute("DELETE FROM wallet_logs WHERE user_id=%s", (user_id,))
            except Exception:
                # If wallet_logs doesn't exist in some deployments, ignore
                pass

            # Remove task history/completions
            try:
                cur.execute("DELETE FROM task_history WHERE user_id=%s", (user_id,))
            except Exception:
                pass

            # Remove admin flags for user before task deletion
            try:
                cur.execute("DELETE FROM admin_flags WHERE user_id=%s", (user_id,))
            except Exception:
                pass

            # Remove tasks created by the user (promotions)
            try:
                cur.execute("DELETE FROM tasks WHERE creator_id=%s", (user_id,))
            except Exception:
                pass

            # Remove daily stats (may cascade)
            try:
                cur.execute("DELETE FROM daily_stats WHERE user_id=%s", (user_id,))
            except Exception:
                pass

            # Remove user reports
            try:
                cur.execute("DELETE FROM user_reports WHERE reporter_id=%s OR reported_user_id=%s", (user_id, user_id))
            except Exception:
                pass

            # Remove admin flags for tasks created by the user
            try:
                cur.execute("DELETE FROM admin_flags WHERE task_id IN (SELECT task_id FROM tasks WHERE creator_id=%s)", (user_id,))
            except Exception:
                pass

            # Soft-delete user and anonymize fields
            deleted_email = f"deleted_{user_id}@deleted.local"
            cur.execute(
                """
                UPDATE users
                SET deleted_at=UTC_TIMESTAMP(),
                    email=%s,
                    name='Deleted User',
                    password_hash=%s,
                    google_id=NULL,
                    device_id=NULL,
                    profile_image=NULL,
                    profile_picture=NULL,
                    coins=0
                WHERE id=%s
                """,
                (deleted_email, hash_password(secrets.token_urlsafe(24)), user_id),
            )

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

