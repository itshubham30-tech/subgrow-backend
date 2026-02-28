from __future__ import annotations

from flask import request

from services.coin_service import CoinService
from services.task_service import TaskService
from utils.jwt_manager import require_auth
from utils.response import fail, ok


class TaskController:
    @staticmethod
    def list_my_promotions():
        user_id = require_auth(request)
        items = TaskService.fetch_my_promotions(user_id=user_id)
        return ok("My promotions", {"items": items})

    @staticmethod
    def list_tasks():
        user_id = require_auth(request)
        page = request.args.get("page", "1")
        limit = request.args.get("limit", "10")
        data = TaskService.fetch_tasks(
            page=int(page),
            limit=int(limit),
            creator_id_exclude=user_id,
            user_id_exclude_completed=user_id,
        )
        return ok("Tasks fetched", data)

    @staticmethod
    def create_task():
        user_id = require_auth(request)
        body = request.get_json(silent=True) or {}
        target_link = (body.get("target_link") or "").strip()
        data = TaskService.create_task(user_id=user_id, target_link=target_link)
        return ok("Task created", data)

    @staticmethod
    def complete_task_from_body():
        user_id = require_auth(request)
        body = request.get_json(silent=True) or {}
        task_id = body.get("task_id")
        if task_id is None:
            return fail("task_id is required", http_code=400)
        try:
            task_id = int(task_id)
        except (TypeError, ValueError):
            return fail("task_id must be a number", http_code=400)
        device_id = (body.get("device_id") or "app").strip()
        ip_address = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()

        result = TaskService.complete_task(
            user_id=user_id,
            task_id=task_id,
            device_id=device_id or "app",
            ip_address=ip_address or "0.0.0.0",
        )
        wallet = CoinService.on_task_reward(user_id=user_id, coins=result["reward_coins"])
        return ok("Task completed", {"reward_coins": result["reward_coins"], "wallet": wallet})

    @staticmethod
    def delete_task(task_id: int):
        user_id = require_auth(request)
        TaskService.delete_task(user_id=user_id, task_id=task_id)
        return ok("Task deleted", {})

    @staticmethod
    def complete_task(task_id: int):
        user_id = require_auth(request)
        body = request.get_json(silent=True) or {}
        device_id = (body.get("device_id") or "").strip()
        ip_address = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()

        result = TaskService.complete_task(
            user_id=user_id,
            task_id=int(task_id),
            device_id=device_id or "app",
            ip_address=ip_address or "0.0.0.0",
        )
        wallet = CoinService.on_task_reward(user_id=user_id, coins=result["reward_coins"])
        return ok("Task completed", {"reward_coins": result["reward_coins"], "wallet": wallet})

    @staticmethod
    def start_task():
        """Start a task - creates task_history record with started_at timestamp."""
        user_id = require_auth(request)
        body = request.get_json(silent=True) or {}
        task_id = body.get("task_id")
        if task_id is None:
            return fail("task_id is required", http_code=400)
        try:
            task_id = int(task_id)
        except (TypeError, ValueError):
            return fail("task_id must be a number", http_code=400)
        
        result = TaskService.start_task(user_id=user_id, task_id=task_id)
        return ok("Task started", result)

    @staticmethod
    def complete_task_new():
        """Complete task with watch_time verification - new flow with timer."""
        user_id = require_auth(request)
        body = request.get_json(silent=True) or {}
        task_id = body.get("task_id")
        watch_time_seconds = body.get("watch_time_seconds")
        device_id = (body.get("device_id") or "").strip()
        ip_address = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()
        
        if task_id is None:
            return fail("task_id is required", http_code=400)
        if watch_time_seconds is None:
            return fail("watch_time_seconds is required", http_code=400)
        
        try:
            task_id = int(task_id)
            watch_time_seconds = int(watch_time_seconds)
        except (TypeError, ValueError):
            return fail("task_id and watch_time_seconds must be numbers", http_code=400)
        
        result = TaskService.complete_task_with_watch_time(
            user_id=user_id,
            task_id=task_id,
            watch_time_seconds=watch_time_seconds,
            device_id=device_id or None,
            ip_address=ip_address or None,
        )
        wallet = CoinService.on_task_reward(user_id=user_id, coins=result["reward_coins"])
        return ok("Task completed", {"reward_coins": result["reward_coins"], "wallet": wallet})

    @staticmethod
    def list_completed_tasks():
        """List all completed tasks for the authenticated user."""
        user_id = require_auth(request)
        page = request.args.get("page", "1")
        limit = request.args.get("limit", "10")
        data = TaskService.fetch_completed_tasks(
            user_id=user_id,
            page=int(page),
            limit=int(limit),
        )
        return ok("Completed tasks fetched", data)

    @staticmethod
    def check_task_status(task_id: int):
        """Check if a specific task is completed by the authenticated user."""
        user_id = require_auth(request)
        is_completed = TaskService.is_task_completed(user_id=user_id, task_id=task_id)
        return ok("Task status checked", {"completed": is_completed})
