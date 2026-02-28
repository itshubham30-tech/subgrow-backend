"""
Authentication Controller - SubGrow/Subs4Subs App
Handles: Register, Login (Email/Password), Google OAuth, Forgot/Reset Password

IMPORTANT NOTES:
- Passwords are stored as secure hashes (scrypt format via werkzeug)
- Never store plain text passwords
- Database: creator_promo_app
- Passwords appear different in DB because they are securely hashed
"""
import secrets
import logging
import hashlib
from datetime import datetime, timedelta

from flask import request, jsonify

from config import config
from database.mysql_connection import get_connection
from utils.jwt_manager import create_access_token, require_auth
from utils.passwords import hash_password, verify_and_upgrade


logger = logging.getLogger(config.APP_NAME)


def _is_valid_email(email: str) -> bool:
    if not email or "@" not in email:
        return False
    local, _, domain = email.partition("@")
    return bool(local) and "." in domain


class AuthController:

    # ================= REGISTER =================
    @staticmethod
    def register():
        """
        Register new user with email/password.
        Returns: {status: bool, message: str, data: {token: str}}
        """
        conn = None
        cur = None
        try:
            data = request.get_json() or {}
            # Trim inputs to prevent whitespace issues
            name = (data.get("name") or "").strip()
            email = (data.get("email") or "").strip().lower()
            password = (data.get("password") or "").strip()
            device_id = (data.get("device_id") or "").strip()

            if not name or not email or not password:
                return jsonify({
                    "status": False,
                    "message": "Name, email, and password are required"
                }), 400
            if not _is_valid_email(email):
                return jsonify({"status": False, "message": "Invalid email address"}), 400

            if len(password) < 6:
                return jsonify({
                    "status": False,
                    "message": "Password must be at least 6 characters"
                }), 400

            conn = get_connection()
            cur = conn.cursor(dictionary=True, buffered=True)

            # Check if email already exists (ignore soft-deleted accounts)
            cur.execute("SELECT id FROM users WHERE email=%s AND deleted_at IS NULL", (email,))
            if cur.fetchone():
                return jsonify({
                    "status": False,
                    "message": "Email already exists"
                }), 400

            # Hash password securely (bcrypt)
            hashed_password = hash_password(password)
            initial_coins = getattr(config, "INITIAL_COINS", 5)

            cur.execute(
                "INSERT INTO users (name, email, password_hash, coins, role, device_id) VALUES (%s, %s, %s, %s, %s, %s)",
                (name, email, hashed_password, initial_coins, "user", device_id or None),
            )

            user_id = cur.lastrowid
            conn.commit()

            token = create_access_token(user_id, role="user")

            return jsonify({
                "status": True,
                "message": "Registered successfully",
                "data": {"token": token}
            })

        except Exception:
            logger.exception("Register error")
            return jsonify({
                "status": False,
                "message": "Registration failed. Please try again."
            }), 500

        finally:
            try:
                if cur:
                    cur.close()
                if conn:
                    conn.close()
            except Exception:
                pass

    # ================= LOGIN =================
    @staticmethod
    def login():
        """
        Login with email/password.
        Uses check_password_hash() to verify against stored hash.
        Returns: {status: bool, message: str, data: {token: str}}
        """
        conn = None
        cur = None
        try:
            data = request.get_json() or {}
            # Trim inputs before checking
            email = (data.get("email") or "").strip().lower()
            password = (data.get("password") or "").strip()

            if not email or not password:
                return jsonify({
                    "status": False,
                    "message": "Email and password required"
                }), 400
            if not _is_valid_email(email):
                return jsonify({"status": False, "message": "Invalid email address"}), 400

            conn = get_connection()
            cur = conn.cursor(dictionary=True, buffered=True)

            # Fetch user with password_hash and google_id (ignore soft-deleted accounts)
            cur.execute(
                "SELECT id, password_hash, google_id, role, device_id FROM users WHERE email=%s AND deleted_at IS NULL",
                (email,),
            )
            user = cur.fetchone()

            if not user:
                return jsonify({
                    "status": False,
                    "message": "Invalid email or password"
                }), 401

            pw_hash = user.get("password_hash")
            google_id = user.get("google_id")
            role = (user.get("role") or "user").lower()
            device_id = (data.get("device_id") or "").strip()

            # Verify password using werkzeug's check_password_hash
            # This compares the provided password against the stored hash (scrypt format)
            ok, upgraded = verify_and_upgrade(password, pw_hash)
            if not ok:
                if google_id:
                    return jsonify({
                        "status": False,
                        "message": "This account uses Google Sign-In. Please use 'Sign in with Google'."
                    }), 401
                return jsonify({
                    "status": False,
                    "message": "Invalid email or password"
                }), 401

            # Upgrade legacy hashes to bcrypt
            if upgraded:
                cur.execute("UPDATE users SET password_hash=%s WHERE id=%s", (upgraded, user["id"]))
                conn.commit()

            # Bind device id if provided (allow multiple accounts per device)
            if device_id and not user.get("device_id"):
                cur.execute("UPDATE users SET device_id=%s WHERE id=%s", (device_id, user["id"]))
                conn.commit()

            token = create_access_token(user["id"], role=role)

            return jsonify({
                "status": True,
                "message": "Login successful",
                "data": {"token": token}
            })

        except Exception:
            logger.exception("Login error")
            return jsonify({
                "status": False,
                "message": "Login failed. Please try again."
            }), 500

        finally:
            try:
                if cur:
                    cur.close()
                if conn:
                    conn.close()
            except Exception:
                pass

    # ================= GOOGLE LOGIN =================
    @staticmethod
    def login_google():
        """
        Login/Register with Google OAuth.
        Reads GOOGLE_CLIENT_ID from .env (supports comma-separated: WEB_ID,ANDROID_ID).
        Verifies token using google.oauth2.id_token.verify_oauth2_token.
        Auto-adds google_id column if missing.
        Updates existing user's google_id if email matches but google_id is null.
        """
        conn = None
        cur = None
        try:
            data = request.get_json() or {}
            id_token_str = (data.get("id_token") or data.get("credential") or "").strip()
            device_id = (data.get("device_id") or "").strip()
            role = "user"

            if not id_token_str:
                return jsonify({
                    "status": False,
                    "message": "id_token required"
                }), 400

            # Read GOOGLE_CLIENT_ID from config (loaded from .env)
            raw_ids = (config.GOOGLE_CLIENT_ID or "").strip()
            if not raw_ids:
                return jsonify({
                    "status": False,
                    "message": "Google Sign-In not configured"
                }), 503

            # Support multiple client IDs (comma-separated: WEB_ID,ANDROID_ID)
            client_ids = [x.strip() for x in raw_ids.split(",") if x.strip()]
            if not client_ids:
                return jsonify({
                    "status": False,
                    "message": "Google Sign-In not configured"
                }), 503

            # Verify Google token against each client ID until one succeeds
            from google.oauth2 import id_token as google_id_token
            from google.auth.transport import requests as google_requests

            req = google_requests.Request()
            id_info = None
            last_err = None

            for cid in client_ids:
                try:
                    id_info = google_id_token.verify_oauth2_token(id_token_str, req, cid)
                    break
                except Exception as e:
                    last_err = e
                    continue

            if not id_info:
                logger.warning("Google token verify error: %s", last_err)
                return jsonify({
                    "status": False,
                    "message": "Invalid Google token. Ensure GOOGLE_CLIENT_ID matches your OAuth credentials."
                }), 401

            google_id = id_info.get("sub")
            email = (id_info.get("email") or "").lower()
            name = id_info.get("name") or "User"
            photo_url = id_info.get("picture")  # Google profile photo URL

            if not google_id:
                return jsonify({
                    "status": False,
                    "message": "Invalid Google token"
                }), 401

            conn = get_connection()
            cur = conn.cursor(dictionary=True, buffered=True)

            # Helper function to ensure profile_image column exists
            def ensure_profile_image_column():
                try:
                    cur.execute("SELECT profile_image FROM users LIMIT 1")
                    cur.fetchone()  # Consume the result to avoid "Unread result found" error
                except ProgrammingError as e:
                    if "Unknown column 'profile_image'" in str(e):
                        cur.execute("ALTER TABLE users ADD COLUMN profile_image VARCHAR(500) NULL")
                        conn.commit()

            # Check if user exists by google_id
            cur.execute(
                "SELECT id, profile_image, role, device_id FROM users WHERE google_id=%s AND deleted_at IS NULL",
                (google_id,),
            )
            user_by_google = cur.fetchone()

            if user_by_google:
                user_id = user_by_google["id"]
                role = (user_by_google.get("role") or "user").lower()
                # Update Google photo URL if available and user doesn't have manual upload
                if photo_url:
                    ensure_profile_image_column()
                    # Only update if profile_image is null (no manual upload)
                    existing_image = user_by_google.get("profile_image")
                    if not existing_image or existing_image == "":
                        cur.execute(
                            "UPDATE users SET profile_image=%s WHERE id=%s",
                            (photo_url, user_id),
                        )
                        conn.commit()
            else:
                # Check if user exists by email (might have registered with email/password)
                if email:
                    cur.execute(
                        "SELECT id, google_id, profile_image, role, device_id FROM users WHERE email=%s AND deleted_at IS NULL",
                        (email,),
                    )
                    user_by_email = cur.fetchone()

                    if user_by_email:
                        user_id = user_by_email["id"]
                        role = (user_by_email.get("role") or "user").lower()
                        # If user exists but google_id is null, update it
                        if not user_by_email.get("google_id"):
                            try:
                                ensure_profile_image_column()
                                # Update google_id and photo URL
                                update_sql = "UPDATE users SET google_id=%s"
                                update_params = [google_id]
                                if photo_url:
                                    update_sql += ", profile_image=%s"
                                    update_params.append(photo_url)
                                update_sql += " WHERE id=%s"
                                update_params.append(user_id)
                                cur.execute(update_sql, tuple(update_params))
                                conn.commit()
                            except Exception as alter_err:
                                # If google_id column doesn't exist, add it
                                if "google_id" in str(alter_err).lower() or "unknown column" in str(alter_err).lower():
                                    try:
                                        cur.execute("ALTER TABLE users ADD COLUMN google_id VARCHAR(255) NULL UNIQUE")
                                        conn.commit()
                                        ensure_profile_image_column()
                                        update_sql = "UPDATE users SET google_id=%s"
                                        update_params = [google_id]
                                        if photo_url:
                                            update_sql += ", profile_image=%s"
                                            update_params.append(photo_url)
                                        update_sql += " WHERE id=%s"
                                        update_params.append(user_id)
                                        cur.execute(update_sql, tuple(update_params))
                                        conn.commit()
                                    except Exception:
                                        pass
                    else:
                        # New user - create account
                        placeholder_hash = hash_password(secrets.token_urlsafe(32))
                        initial_coins = getattr(config, "INITIAL_COINS", 5)

                        try:
                            ensure_profile_image_column()
                            # Always include profile_image in INSERT if photo_url exists
                            insert_sql = "INSERT INTO users (name, email, password_hash, coins, google_id, role"
                            insert_params = [name, email, placeholder_hash, initial_coins, google_id, "user"]
                            if photo_url:
                                insert_sql += ", profile_image) VALUES (%s, %s, %s, %s, %s, %s, %s)"
                                insert_params.append(photo_url)
                            else:
                                insert_sql += ") VALUES (%s, %s, %s, %s, %s, %s)"
                            cur.execute(insert_sql, tuple(insert_params))
                            user_id = cur.lastrowid
                            conn.commit()
                        except Exception as insert_err:
                            # If google_id column doesn't exist, add it and retry
                            if "google_id" in str(insert_err).lower() or "unknown column" in str(insert_err).lower():
                                try:
                                    cur.execute("ALTER TABLE users ADD COLUMN google_id VARCHAR(255) NULL UNIQUE")
                                    conn.commit()
                                    ensure_profile_image_column()
                                    # Retry INSERT with profile_image
                                    insert_sql = "INSERT INTO users (name, email, password_hash, coins, google_id, role"
                                    insert_params = [name, email, placeholder_hash, initial_coins, google_id, "user"]
                                    if photo_url:
                                        insert_sql += ", profile_image) VALUES (%s, %s, %s, %s, %s, %s, %s)"
                                        insert_params.append(photo_url)
                                    else:
                                        insert_sql += ") VALUES (%s, %s, %s, %s, %s, %s)"
                                    cur.execute(insert_sql, tuple(insert_params))
                                    user_id = cur.lastrowid
                                    conn.commit()
                                except Exception:
                                    raise
                            else:
                                raise

            # Bind device id if provided (allow multiple accounts per device)
            if device_id and user_id:
                cur.execute("UPDATE users SET device_id=%s WHERE id=%s", (device_id, user_id))
                conn.commit()

            token = create_access_token(user_id, role=role or "user")

            return jsonify({
                "status": True,
                "message": "Login successful",
                "data": {"token": token}
            })

        except Exception:
            logger.exception("Google login error")
            return jsonify({
                "status": False,
                "message": "Google login failed. Please try again."
            }), 500

        finally:
            try:
                if cur:
                    # Ensure all results are consumed before closing
                    try:
                        cur.fetchall()  # Clear any remaining unread results
                    except Exception:
                        pass
                    cur.close()
                if conn:
                    conn.close()
            except Exception:
                pass

    # ================= LOGOUT =================
    @staticmethod
    def logout():
        """
        Logout: clear device_id for this user so the same device can be used
        by another account. Call with valid Bearer token.
        """
        user_id = require_auth(request)
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute("UPDATE users SET device_id = NULL WHERE id = %s", (user_id,))
            conn.commit()
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()
        return jsonify({"status": True, "message": "Logged out"})

    # ================= FORGOT PASSWORD =================
    @staticmethod
    def forgot_password():
        """
        Request password reset.
        Returns reset_token in data if user exists and has password.
        For security, always returns success even if email doesn't exist.
        """
        conn = None
        cur = None
        try:
            data = request.get_json() or {}
            email = (data.get("email") or "").strip().lower()

            if not email:
                return jsonify({
                    "status": False,
                    "message": "Email required"
                }), 400

            conn = get_connection()
            cur = conn.cursor(dictionary=True, buffered=True)

            # Check if user exists and has password (not Google-only), ignore deleted accounts
            cur.execute("SELECT id, google_id FROM users WHERE email=%s AND deleted_at IS NULL", (email,))
            user = cur.fetchone()

            # Don't reveal if email exists (security best practice)
            if not user:
                return jsonify({
                    "status": True,
                    "message": "If that email exists, we sent reset instructions.",
                    "data": {},
                })

            # Google-only users can't reset password via email
            if user.get("google_id"):
                return jsonify({
                    "status": True,
                    "message": "If that email exists, we sent reset instructions.",
                    "data": {},
                })

            # Generate secure reset token
            reset_token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(reset_token.encode("utf-8")).hexdigest()
            expires_at = datetime.utcnow() + timedelta(hours=1)

            # Store reset token (ensure table exists)
            try:
                cur.execute(
                    "INSERT INTO password_reset_tokens (email, token, expires_at) VALUES (%s, %s, %s)",
                    (email, token_hash, expires_at),
                )
                conn.commit()
            except Exception as e:
                # If table doesn't exist, create it
                if "password_reset_tokens" in str(e).lower() or "doesn't exist" in str(e).lower():
                    cur.execute("""
                        CREATE TABLE IF NOT EXISTS password_reset_tokens (
                            id INT AUTO_INCREMENT PRIMARY KEY,
                            email VARCHAR(255) NOT NULL,
                            token VARCHAR(255) NOT NULL,
                            expires_at DATETIME NOT NULL,
                            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                            INDEX idx_token (token),
                            INDEX idx_email (email)
                        )
                    """)
                    conn.commit()
                    cur.execute(
                        "INSERT INTO password_reset_tokens (email, token, expires_at) VALUES (%s, %s, %s)",
                        (email, token_hash, expires_at),
                    )
                    conn.commit()

            payload = {"reset_token": reset_token} if (config.DEBUG or config.EXPOSE_RESET_TOKEN) else {}
            return jsonify({
                "status": True,
                "message": "If that email exists, we sent reset instructions.",
                "data": payload,
            })

        except Exception:
            logger.exception("Forgot password error")
            return jsonify({
                "status": False,
                "message": "Request failed. Please try again."
            }), 500

        finally:
            try:
                if cur:
                    cur.close()
                if conn:
                    conn.close()
            except Exception:
                pass

    # ================= RESET PASSWORD =================
    @staticmethod
    def reset_password():
        """
        Reset password using token from forgot_password.
        Updates password_hash in users table.
        Deletes used token.
        """
        conn = None
        cur = None
        try:
            data = request.get_json() or {}
            token = (data.get("token") or "").strip()
            new_password = (data.get("new_password") or "").strip()

            logger.info("Reset password request received")

            if not token:
                return jsonify({
                    "status": False,
                    "message": "Reset token is required"
                }), 400

            if not new_password:
                return jsonify({
                    "status": False,
                    "message": "New password is required"
                }), 400

            if len(new_password) < 6:
                return jsonify({
                    "status": False,
                    "message": "Password must be at least 6 characters"
                }), 400

            conn = get_connection()
            cur = conn.cursor(dictionary=True, buffered=True)

            # Check if token exists (hashed, fallback to legacy plain token)
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            cur.execute("SELECT email, expires_at FROM password_reset_tokens WHERE token=%s", (token_hash,))
            token_row = cur.fetchone()
            if not token_row:
                cur.execute("SELECT email, expires_at FROM password_reset_tokens WHERE token=%s", (token,))
                token_row = cur.fetchone()

            if not token_row:
                return jsonify({
                    "status": False,
                    "message": "Invalid reset token. Please request a new one."
                }), 400

            # Check expiry using UTC datetime
            expires_at = token_row["expires_at"]
            now_utc = datetime.utcnow()
            
            logger.info("Reset password token expiry check")
            
            # Compare datetime objects (MySQL returns datetime, Python uses datetime.utcnow())
            if expires_at < now_utc:
                # Delete expired token
                cur.execute("DELETE FROM password_reset_tokens WHERE token=%s", (token_hash,))
                conn.commit()
                return jsonify({
                    "status": False,
                    "message": "Reset token has expired. Please request a new one."
                }), 400

            email = token_row["email"]
            logger.info("Reset password token valid for email")

            # Hash new password securely (bcrypt)
            hashed = hash_password(new_password)

            # Update user's password
            cur.execute("UPDATE users SET password_hash=%s WHERE email=%s AND deleted_at IS NULL", (hashed, email))
            rows_updated = cur.rowcount
            
            if rows_updated == 0:
                return jsonify({
                    "status": False,
                    "message": "User account not found"
                }), 404

            # Delete used token (hashed + legacy)
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            cur.execute("DELETE FROM password_reset_tokens WHERE token=%s", (token_hash,))
            cur.execute("DELETE FROM password_reset_tokens WHERE token=%s", (token,))
            conn.commit()

            return jsonify({
                "status": True,
                "message": "Password updated successfully. You can now login."
            })

        except Exception:
            logger.exception("Reset password error")
            return jsonify({
                "status": False,
                "message": f"Reset failed: {str(e)}"
            }), 500

        finally:
            try:
                if cur:
                    cur.close()
                if conn:
                    conn.close()
            except Exception:
                pass
