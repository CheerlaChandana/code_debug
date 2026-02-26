"""
Celery task configuration for asynchronous document analysis
"""

import os
import time
import uuid
from celery import Celery, Task
from celery.signals import task_prerun, task_postrun
from datetime import datetime, timedelta

from database import SessionLocal, AnalysisTask, AnalysisResult
from agents import financial_analyst
from task import analyze_financial_document
from crewai import Crew, Process

# Celery Configuration
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")

# Create Celery app
celery_app = Celery(
    "financial_analyzer",
    broker=CELERY_BROKER_URL,
    backend=CELERY_RESULT_BACKEND
)

# Celery Configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes hard limit
    task_soft_time_limit=25 * 60,  # 25 minutes soft limit
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    result_expires=3600,  # Results expire after 1 hour
    task_acks_late=True,
    worker_disable_rate_limits=False,
    broker_connection_retry_on_startup=True,
)


class CallbackTask(Task):
    """Task with custom callbacks for database state management"""
    autoretry_for = (Exception,)
    retry_kwargs = {'max_retries': 3}
    retry_backoff = True
    retry_backoff_max = 600
    retry_jitter = True


@celery_app.task(bind=True, base=CallbackTask, name="financial_analyzer.analyze_document")
def analyze_document_task(
    self,
    task_id: str,
    user_id: str,
    file_path: str,
    query: str,
    filename: str
) -> dict:
    """
    Asynchronous task to analyze financial documents
    
    Args:
        task_id: Unique task identifier
        user_id: User identifier
        file_path: Path to uploaded file
        query: Analysis query from user
        filename: Original filename
        
    Returns:
        Dictionary with analysis results
    """
    db = SessionLocal()
    start_time = time.time()
    
    try:
        # Update task status to processing
        analysis_task = db.query(AnalysisTask).filter(AnalysisTask.id == task_id).first()
        if analysis_task:
            analysis_task.status = "processing"
            analysis_task.started_at = datetime.utcnow()
            analysis_task.celery_task_id = self.request.id
            db.commit()
        
        # Update task state
        self.update_state(state='PROGRESS', meta={'current': 0, 'total': 100})
        
        # Run the financial analysis crew
        financial_crew = Crew(
            agents=[financial_analyst],
            tasks=[analyze_financial_document],
            process=Process.sequential,
        )
        
        # Execute crew
        self.update_state(state='PROGRESS', meta={'current': 50, 'total': 100})
        result = financial_crew.kickoff({'query': query, 'file_path': file_path})
        
        # Calculate processing time
        processing_time = time.time() - start_time
        
        # Store results in database
        analysis_result = AnalysisResult(
            id=str(uuid.uuid4()),
            task_id=task_id,
            user_id=user_id,
            filename=filename,
            query=query,
            analysis_output=str(result),
            processing_time_seconds=processing_time,
            summary=extract_summary(str(result)),
            confidence_score=0.85  # Placeholder - could be calculated from result
        )
        
        db.add(analysis_result)
        
        # Update task status to completed
        analysis_task = db.query(AnalysisTask).filter(AnalysisTask.id == task_id).first()
        if analysis_task:
            analysis_task.status = "completed"
            analysis_task.completed_at = datetime.utcnow()
        
        db.commit()
        
        self.update_state(state='PROGRESS', meta={'current': 100, 'total': 100})
        
        return {
            "task_id": task_id,
            "status": "completed",
            "result_id": analysis_result.id,
            "processing_time": processing_time,
            "analysis": str(result)
        }
        
    except Exception as e:
        processing_time = time.time() - start_time
        
        # Update task with error
        analysis_task = db.query(AnalysisTask).filter(AnalysisTask.id == task_id).first()
        if analysis_task:
            analysis_task.error_message = str(e)
            analysis_task.retry_count += 1
            
            if analysis_task.retry_count >= analysis_task.max_retries:
                analysis_task.status = "failed"
                analysis_task.completed_at = datetime.utcnow()
            else:
                analysis_task.status = "pending"  # Retry
        
        db.commit()
        
        return {
            "task_id": task_id,
            "status": "failed",
            "error": str(e),
            "retry_count": analysis_task.retry_count if analysis_task else 0,
            "processing_time": processing_time
        }
    
    finally:
        db.close()


@celery_app.task(bind=True, name="financial_analyzer.cleanup_old_tasks")
def cleanup_old_tasks(self, days: int = 30) -> dict:
    """
    Cleanup old analysis tasks and results from database
    
    Args:
        days: Number of days to keep (default: 30)
        
    Returns:
        Dictionary with cleanup statistics
    """
    db = SessionLocal()
    
    try:
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        # Delete old analysis results
        old_results = db.query(AnalysisResult).filter(
            AnalysisResult.created_at < cutoff_date
        ).all()
        
        result_count = len(old_results)
        for result in old_results:
            db.delete(result)
        
        # Delete old failed tasks without results
        old_tasks = db.query(AnalysisTask).filter(
            AnalysisTask.created_at < cutoff_date,
            AnalysisTask.status == "failed",
            ~AnalysisTask.id.in_(db.query(AnalysisResult.task_id))
        ).all()
        
        task_count = len(old_tasks)
        for task in old_tasks:
            db.delete(task)
        
        db.commit()
        
        return {
            "status": "success",
            "results_deleted": result_count,
            "tasks_deleted": task_count,
            "cutoff_date": cutoff_date.isoformat()
        }
    
    finally:
        db.close()


def extract_summary(analysis_text: str, max_length: int = 500) -> str:
    """Extract a summary from analysis text"""
    lines = analysis_text.split('\n')
    summary_lines = [line for line in lines if line.strip()][:5]
    summary = ' '.join(summary_lines)
    return summary[:max_length] if summary else "Analysis completed"


# Task event handlers for monitoring
@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **kw):
    """Handle task pre-run events"""
    print(f"Task {task.name} [{task_id}] started")


@task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **kw):
    """Handle task post-run events"""
    print(f"Task {task.name} [{task_id}] completed with result: {state}")
