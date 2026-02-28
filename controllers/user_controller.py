from __future__ import annotations

from flask import request

from services.user_service import UserService
from database.mysql_connection import get_connection
from utils.jwt_manager import require_auth
from utils.response import ok, fail


class UserController:
    @staticmethod
    def me():
        user_id = require_auth(request)
        data = UserService.get_profile(user_id)
        return ok("Profile fetched", data)

    @staticmethod
    def update_profile():
        user_id = require_auth(request)
        body = request.get_json(silent=True) or {}
        name = body.get("name")
        profile_picture = body.get("profile_picture")
        data = UserService.update_profile(
            user_id=user_id,
            name=name,
            profile_picture=profile_picture,
        )
        return ok("Profile updated", data)

    @staticmethod
    def upload_profile_image():
        """Upload profile image via multipart/form-data."""
        user_id = require_auth(request)
        
        if 'image' not in request.files:
            return fail("No image file provided", http_code=400)
        
        file = request.files['image']
        if file.filename == '':
            return fail("No file selected", http_code=400)
        
        # Validate file
        allowed_extensions = {'jpg', 'jpeg', 'png'}
        file_ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
        
        if file_ext not in allowed_extensions:
            return fail("Invalid file type. Only JPG, JPEG, and PNG are allowed.", http_code=400)
        
        # Validate file size (5MB max)
        file.seek(0, 2)  # Seek to end
        file_size = file.tell()
        file.seek(0)  # Reset to beginning
        
        max_size = 5 * 1024 * 1024  # 5MB
        if file_size > max_size:
            return fail("File size exceeds 5MB limit", http_code=400)
        
        try:
            data = UserService.upload_profile_image(user_id, file, file_ext)
            return ok("Profile image uploaded successfully", data)
        except Exception as e:
            return fail(f"Upload failed: {str(e)}", http_code=500)

    @staticmethod
    def daily_stats():
        user_id = require_auth(request)
        data = UserService.get_daily_stats(user_id)
        return ok("Daily stats fetched", data)

    @staticmethod
    def delete_me():
        """Permanently delete the authenticated user's account and related data."""
        user_id = require_auth(request)
        UserService.delete_account(user_id)
        return ok("Account deleted", {})

    @staticmethod
    def report_user():
        user_id = require_auth(request)
        body = request.get_json(silent=True) or {}
        reported_user_id = body.get("reported_user_id")
        reason = (body.get("reason") or "").strip()
        if reported_user_id is None:
            return fail("reported_user_id is required", http_code=400)
        if not reason:
            return fail("reason is required", http_code=400)
        try:
            reported_user_id = int(reported_user_id)
        except (TypeError, ValueError):
            return fail("reported_user_id must be a number", http_code=400)

        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO user_reports (reporter_id, reported_user_id, reason)
                VALUES (%s, %s, %s)
                """,
                (user_id, reported_user_id, reason),
            )
            conn.commit()
            return ok("Report submitted", {})
        finally:
            try:
                cur.close()
            except Exception:
                pass
            conn.close()

