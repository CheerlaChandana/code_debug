"""
Worker startup script for Celery
Run with: celery -A worker worker --loglevel=info
"""

import os
import logging
from celery import Celery
from celery.schedules import crontab
from celery_app import celery_app, cleanup_old_tasks

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configure periodic tasks
celery_app.conf.beat_schedule = {
    'cleanup-old-tasks-daily': {
        'task': 'financial_analyzer.cleanup_old_tasks',
        'schedule': crontab(hour=2, minute=0),  # Run at 2 AM daily
        'kwargs': {'days': 30}
    },
    'cleanup-old-tasks-weekly': {
        'task': 'financial_analyzer.cleanup_old_tasks',
        'schedule': crontab(day_of_week=0, hour=3, minute=0),  # Run on Sundays at 3 AM
        'kwargs': {'days': 90}
    },
}

if __name__ == '__main__':
    logger.info("Starting Celery worker...")
    celery_app.start()
