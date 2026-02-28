from __future__ import annotations

from flask import Blueprint

from controllers.task_controller import TaskController
from utils.rate_limiter import limiter

task_bp = Blueprint("tasks", __name__)


@task_bp.get("")
def list_tasks():
    return TaskController.list_tasks()


@task_bp.get("/my-promotions")
def list_my_promotions():
    return TaskController.list_my_promotions()


@task_bp.post("/create")
@limiter.limit("10 per hour")
def create():
    return TaskController.create_task()


@task_bp.delete("/<int:task_id>")
def delete_task(task_id: int):
    return TaskController.delete_task(task_id)


@task_bp.post("/complete")
@limiter.limit("30 per hour")
def complete_by_body():
    return TaskController.complete_task_from_body()


@task_bp.post("/<int:task_id>/complete")
@limiter.limit("30 per hour")
def complete(task_id: int):
    return TaskController.complete_task(task_id)


@task_bp.post("/start")
@limiter.limit("60 per hour")
def start_task():
    return TaskController.start_task()


@task_bp.post("/complete-with-watch")
@limiter.limit("30 per hour")
def complete_task_new():
    return TaskController.complete_task_new()


@task_bp.get("/completed")
def list_completed_tasks():
    return TaskController.list_completed_tasks()


@task_bp.get("/<int:task_id>/status")
def check_task_status(task_id: int):
    return TaskController.check_task_status(task_id)
