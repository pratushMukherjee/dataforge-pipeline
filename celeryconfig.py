"""Celery config wrapper importing defaults from app settings."""
from app.config import settings

broker_url = settings.broker_url
result_backend = "cache+memory://"
task_always_eager = settings.celery_task_always_eager
task_serializer = "json"
result_serializer = "json"
accept_content = ["json"]
timezone = "UTC"
enable_utc = True
