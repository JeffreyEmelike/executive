from celery import Celery

from app.agent.runner import execute
from app.core.config import get_settings

celery_app = Celery("executive", broker=get_settings().redis_url)
celery_app.conf.update(task_ignore_result=True, worker_prefetch_multiplier=1,
                       task_time_limit=240, broker_connection_retry_on_startup=True)


@celery_app.task(name="run_execution")
def run_execution(execution_id: str) -> None:
    execute(execution_id)