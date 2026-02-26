from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Depends, Query, BackgroundTasks
from fastapi.responses import JSONResponse
import os
import uuid
import asyncio
import time
from typing import Optional, List
from datetime import datetime, timedelta
import logging

from sqlalchemy.orm import Session
from celery.result import AsyncResult

from database import init_db, get_db, AnalysisTask, AnalysisResult, User
from celery_app import celery_app, analyze_document_task, cleanup_old_tasks
from crud import UserCRUD, AnalysisTaskCRUD, AnalysisResultCRUD
from schemas import (
    UserCreate, UserResponse,
    AnalysisTaskResponse, SubmitAnalysisRequest, SubmitAnalysisResponse,
    AnalysisResultResponse, AnalysisResultSummary,
    TaskProgressResponse, CeleryTaskStatusResponse,
    BatchAnalysisRequest, BatchAnalysisResponse,
    AnalysisSearchRequest, PaginatedResponse,
    ErrorResponse
)
from crewai import Crew, Process
from agents import financial_analyst
from task import analyze_financial_document

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Financial Document Analyzer - Queue Enhanced",
    description="Asynchronous document analysis with queue worker and database",
    version="2.0.0"
)

# Initialize database
@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    init_db()
    logger.info("Database initialized")


def run_crew_sync(query: str, file_path: str="data/sample.pdf"):
    """Run crew synchronously"""
    financial_crew = Crew(
        agents=[financial_analyst],
        tasks=[analyze_financial_document],
        process=Process.sequential,
    )
    
    result = financial_crew.kickoff({'query': query})
    return result

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "message": "Financial Document Analyzer API v2.0 is running",
        "features": [
            "Asynchronous task processing with Celery",
            "Redis queue support",
            "Database persistence",
            "Task progress tracking",
            "Batch analysis support",
            "User management"
        ]
    }


# ==================== USER ENDPOINTS ====================

@app.post("/users/", response_model=UserResponse)
async def create_user(user: UserCreate, db: Session = Depends(get_db)):
    """Create a new user"""
    existing_user = UserCRUD.get_by_email(db, user.email)
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    existing_username = UserCRUD.get_by_username(db, user.username)
    if existing_username:
        raise HTTPException(status_code=400, detail="Username already taken")
    
    new_user = UserCRUD.create(db, user.email, user.username)
    return new_user


@app.get("/users/{user_id}", response_model=UserResponse)
async def get_user(user_id: str, db: Session = Depends(get_db)):
    """Get user by ID"""
    user = UserCRUD.get_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@app.get("/users/", response_model=List[UserResponse])
async def list_users(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """List all users"""
    users = UserCRUD.list_users(db, skip=skip, limit=limit)
    return users


# ==================== ANALYSIS TASK ENDPOINTS ====================

@app.post("/analyze", response_model=SubmitAnalysisResponse)
async def submit_analysis(
    file: UploadFile = File(...),
    query: str = Form(default="Analyze this financial document for investment insights"),
    user_id: str = Form(default="default-user"),
    db: Session = Depends(get_db)
):
    """
    Submit a financial document for asynchronous analysis
    
    - Validates and saves the uploaded file
    - Creates a database task record
    - Submits analysis to Celery queue
    - Returns task ID for progress tracking
    """
    
    file_id = str(uuid.uuid4())
    file_path = f"data/financial_document_{file_id}.pdf"
    
    try:
        # Ensure data directory exists
        os.makedirs("data", exist_ok=True)
        
        # Save uploaded file
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        # Validate query
        if not query or query == "":
            query = "Analyze this financial document for investment insights"
        
        # Create task record in database
        analysis_task = AnalysisTaskCRUD.create(
            db=db,
            user_id=user_id,
            filename=file.filename,
            query=query.strip()
        )
        
        # Submit to Celery queue
        celery_task = analyze_document_task.delay(
            task_id=analysis_task.id,
            user_id=user_id,
            file_path=file_path,
            query=query.strip(),
            filename=file.filename
        )
        
        # Update task with Celery ID
        analysis_task.celery_task_id = celery_task.id
        db.commit()
        
        logger.info(f"Task {analysis_task.id} submitted to queue (Celery ID: {celery_task.id})")
        
        return SubmitAnalysisResponse(
            task_id=analysis_task.id,
            status="pending",
            message=f"Analysis queued for processing. Check status with task_id: {analysis_task.id}",
            created_at=analysis_task.created_at
        )
        
    except Exception as e:
        logger.error(f"Error submitting analysis: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error processing financial document: {str(e)}"
        )


@app.get("/tasks/{task_id}", response_model=AnalysisTaskResponse)
async def get_task(task_id: str, db: Session = Depends(get_db)):
    """Get task details"""
    task = AnalysisTaskCRUD.get_by_id(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.get("/tasks/{task_id}/progress", response_model=TaskProgressResponse)
async def get_task_progress(task_id: str, db: Session = Depends(get_db)):
    """Get task progress (Celery integration)"""
    task = AnalysisTaskCRUD.get_by_id(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    progress = 0
    celery_status = None
    
    if task.celery_task_id:
        celery_result = AsyncResult(task.celery_task_id, app=celery_app)
        celery_status = celery_result.state
        
        if celery_status == 'PROGRESS':
            progress = celery_result.info.get('current', 0) if celery_result.info else 0
        elif celery_status == 'SUCCESS':
            progress = 100
        elif task.status == "completed":
            progress = 100
    
    return TaskProgressResponse(
        task_id=task_id,
        status=task.status,
        progress=progress,
        celery_task_id=task.celery_task_id,
        error_message=task.error_message
    )


@app.get("/tasks/user/{user_id}", response_model=List[AnalysisTaskResponse])
async def get_user_tasks(
    user_id: str,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Get all tasks for a user"""
    tasks = AnalysisTaskCRUD.list_by_user(db, user_id, skip=skip, limit=limit)
    return tasks


@app.get("/tasks/status/{status}", response_model=List[AnalysisTaskResponse])
async def get_tasks_by_status(
    status: str,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Get all tasks with specific status"""
    tasks = AnalysisTaskCRUD.list_by_status(db, status, skip=skip, limit=limit)
    return tasks


# ==================== ANALYSIS RESULT ENDPOINTS ====================

@app.get("/results/{result_id}", response_model=AnalysisResultResponse)
async def get_result(result_id: str, db: Session = Depends(get_db)):
    """Get analysis result"""
    result = AnalysisResultCRUD.get_by_id(db, result_id)
    if not result:
        raise HTTPException(status_code=404, detail="Result not found")
    return result


@app.get("/results/task/{task_id}", response_model=AnalysisResultResponse)
async def get_result_by_task(task_id: str, db: Session = Depends(get_db)):
    """Get result by task ID"""
    result = AnalysisResultCRUD.get_by_task_id(db, task_id)
    if not result:
        raise HTTPException(status_code=404, detail="Result not found")
    return result


@app.get("/results/user/{user_id}", response_model=PaginatedResponse)
async def get_user_results(
    user_id: str,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Get all results for a user"""
    results = AnalysisResultCRUD.list_by_user(db, user_id, skip=skip, limit=limit)
    total = db.query(AnalysisResult).filter(AnalysisResult.user_id == user_id).count()
    
    return PaginatedResponse(
        total=total,
        skip=skip,
        limit=limit,
        items=[{
            "id": r.id,
            "task_id": r.task_id,
            "filename": r.filename,
            "query": r.query,
            "summary": r.summary,
            "processing_time_seconds": r.processing_time_seconds,
            "confidence_score": r.confidence_score,
            "created_at": r.created_at
        } for r in results]
    )


@app.post("/results/search")
async def search_results(
    request: AnalysisSearchRequest,
    user_id: str = Query(...),
    db: Session = Depends(get_db)
):
    """Search analysis results"""
    if request.search_term:
        results = AnalysisResultCRUD.search_by_query(
            db, user_id, request.search_term,
            skip=request.skip, limit=request.limit
        )
    else:
        results = AnalysisResultCRUD.list_by_user(
            db, user_id, skip=request.skip, limit=request.limit
        )
    
    total = db.query(AnalysisResult).filter(AnalysisResult.user_id == user_id).count()
    
    return PaginatedResponse(
        total=total,
        skip=request.skip,
        limit=request.limit,
        items=[{
            "id": r.id,
            "task_id": r.task_id,
            "filename": r.filename,
            "query": r.query,
            "summary": r.summary,
            "processing_time_seconds": r.processing_time_seconds,
            "confidence_score": r.confidence_score,
            "created_at": r.created_at
        } for r in results]
    )


@app.delete("/results/{result_id}")
async def delete_result(result_id: str, db: Session = Depends(get_db)):
    """Delete an analysis result"""
    success = AnalysisResultCRUD.delete(db, result_id)
    if not success:
        raise HTTPException(status_code=404, detail="Result not found")
    return {"message": "Result deleted successfully"}


# ==================== BATCH OPERATIONS ====================

@app.post("/batch/analyze", response_model=BatchAnalysisResponse)
async def batch_analyze(
    request: BatchAnalysisRequest,
    user_id: str = Form(default="default-user"),
    db: Session = Depends(get_db)
):
    """Submit multiple documents for batch analysis"""
    
    batch_id = str(uuid.uuid4())
    tasks = []
    
    try:
        os.makedirs("data", exist_ok=True)
        
        for idx, doc_request in enumerate(request.documents):
            file_id = str(uuid.uuid4())
            file_path = f"data/batch_{batch_id}_{idx}_{file_id}.pdf"
            
            # Create task record
            analysis_task = AnalysisTaskCRUD.create(
                db=db,
                user_id=user_id,
                filename=doc_request.filename,
                query=doc_request.query
            )
            
            # Submit to Celery queue
            celery_task = analyze_document_task.delay(
                task_id=analysis_task.id,
                user_id=user_id,
                file_path=file_path,
                query=doc_request.query,
                filename=doc_request.filename
            )
            
            analysis_task.celery_task_id = celery_task.id
            db.commit()
            
            tasks.append(analysis_task)
        
        return BatchAnalysisResponse(
            batch_id=batch_id,
            task_count=len(tasks),
            tasks=tasks
        )
        
    except Exception as e:
        logger.error(f"Error in batch analysis: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Batch processing error: {str(e)}")


# ==================== CELERY MONITORING ====================

@app.get("/celery/task/{celery_task_id}")
async def get_celery_task_status(celery_task_id: str):
    """Get Celery task status"""
    task_result = AsyncResult(celery_task_id, app=celery_app)
    
    return {
        "task_id": celery_task_id,
        "state": task_result.state,
        "current": task_result.info.get('current') if isinstance(task_result.info, dict) else None,
        "total": task_result.info.get('total') if isinstance(task_result.info, dict) else None,
        "status": task_result.info if task_result.state == 'PROGRESS' else None,
        "result": task_result.result if task_result.state == 'SUCCESS' else None
    }


@app.post("/celery/purge")
async def purge_queue():
    """Purge all pending tasks from queue (admin only)"""
    celery_app.control.purge()
    return {"message": "Queue purged successfully"}


@app.post("/maintenance/cleanup")
async def trigger_cleanup(days: int = Query(30, ge=1, le=365)):
    """Trigger cleanup of old tasks and results"""
    cleanup_task = cleanup_old_tasks.delay(days=days)
    return {
        "message": f"Cleanup task scheduled (keeping data for {days} days)",
        "cleanup_task_id": cleanup_task.id
    }


# ==================== SYNCHRONOUS ENDPOINT (Direct Analysis) ====================

@app.post("/analyze/sync")
async def analyze_sync(
    file: UploadFile = File(...),
    query: str = Form(default="Analyze this financial document for investment insights")
):
    """
    Synchronous analysis endpoint (direct processing, no queue)
    WARNING: This blocks the API worker. Use async endpoint for production.
    """
    
    file_id = str(uuid.uuid4())
    file_path = f"data/financial_document_{file_id}.pdf"
    
    try:
        os.makedirs("data", exist_ok=True)
        
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        if not query or query == "":
            query = "Analyze this financial document for investment insights"
        
        # Process synchronously
        response = run_crew_sync(query=query.strip(), file_path=file_path)
        
        return {
            "status": "success",
            "query": query,
            "analysis": str(response),
            "file_processed": file.filename
        }
        
    except Exception as e:
        logger.error(f"Error in synchronous analysis: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing document: {str(e)}")
    
    finally:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except:
                pass


# ==================== ERROR HANDLING ====================

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Custom HTTP exception handler"""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            detail=exc.detail,
            timestamp=datetime.utcnow(),
            request_id=str(uuid.uuid4())
        ).dict()
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=os.getenv("RELOAD", "False") == "True",
        workers=4
    )