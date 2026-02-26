"""
Database CRUD operations for Financial Document Analyzer
"""

from datetime import datetime
from typing import Optional, List
import uuid
from sqlalchemy.orm import Session

from database import User, AnalysisTask, AnalysisResult


class UserCRUD:
    """CRUD operations for User model"""
    
    @staticmethod
    def create(db: Session, email: str, username: str) -> User:
        """Create a new user"""
        user = User(
            id=str(uuid.uuid4()),
            email=email,
            username=username
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    
    @staticmethod
    def get_by_id(db: Session, user_id: str) -> Optional[User]:
        """Get user by ID"""
        return db.query(User).filter(User.id == user_id).first()
    
    @staticmethod
    def get_by_email(db: Session, email: str) -> Optional[User]:
        """Get user by email"""
        return db.query(User).filter(User.email == email).first()
    
    @staticmethod
    def get_by_username(db: Session, username: str) -> Optional[User]:
        """Get user by username"""
        return db.query(User).filter(User.username == username).first()
    
    @staticmethod
    def list_users(db: Session, skip: int = 0, limit: int = 100) -> List[User]:
        """List all active users"""
        return db.query(User).filter(User.is_active == True).offset(skip).limit(limit).all()


class AnalysisTaskCRUD:
    """CRUD operations for AnalysisTask model"""
    
    @staticmethod
    def create(
        db: Session,
        user_id: str,
        filename: str,
        query: str,
        max_retries: int = 3
    ) -> AnalysisTask:
        """Create a new analysis task"""
        task = AnalysisTask(
            id=str(uuid.uuid4()),
            user_id=user_id,
            filename=filename,
            query=query,
            status="pending",
            max_retries=max_retries
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        return task
    
    @staticmethod
    def get_by_id(db: Session, task_id: str) -> Optional[AnalysisTask]:
        """Get task by ID"""
        return db.query(AnalysisTask).filter(AnalysisTask.id == task_id).first()
    
    @staticmethod
    def get_by_celery_id(db: Session, celery_task_id: str) -> Optional[AnalysisTask]:
        """Get task by Celery task ID"""
        return db.query(AnalysisTask).filter(AnalysisTask.celery_task_id == celery_task_id).first()
    
    @staticmethod
    def list_by_user(db: Session, user_id: str, skip: int = 0, limit: int = 100) -> List[AnalysisTask]:
        """List all tasks for a user"""
        return db.query(AnalysisTask).filter(AnalysisTask.user_id == user_id).offset(skip).limit(limit).all()
    
    @staticmethod
    def list_by_status(db: Session, status: str, skip: int = 0, limit: int = 100) -> List[AnalysisTask]:
        """List all tasks with a specific status"""
        return db.query(AnalysisTask).filter(AnalysisTask.status == status).offset(skip).limit(limit).all()
    
    @staticmethod
    def update_status(db: Session, task_id: str, status: str) -> Optional[AnalysisTask]:
        """Update task status"""
        task = db.query(AnalysisTask).filter(AnalysisTask.id == task_id).first()
        if task:
            task.status = status
            if status == "processing":
                task.started_at = datetime.utcnow()
            elif status in ["completed", "failed"]:
                task.completed_at = datetime.utcnow()
            db.commit()
            db.refresh(task)
        return task
    
    @staticmethod
    def update_error(db: Session, task_id: str, error_message: str) -> Optional[AnalysisTask]:
        """Update task with error message"""
        task = db.query(AnalysisTask).filter(AnalysisTask.id == task_id).first()
        if task:
            task.error_message = error_message
            db.commit()
            db.refresh(task)
        return task


class AnalysisResultCRUD:
    """CRUD operations for AnalysisResult model"""
    
    @staticmethod
    def create(
        db: Session,
        task_id: str,
        user_id: str,
        filename: str,
        query: str,
        analysis_output: str,
        processing_time_seconds: float,
        summary: Optional[str] = None,
        tokens_used: Optional[int] = None,
        confidence_score: Optional[float] = None
    ) -> AnalysisResult:
        """Create a new analysis result"""
        result = AnalysisResult(
            id=str(uuid.uuid4()),
            task_id=task_id,
            user_id=user_id,
            filename=filename,
            query=query,
            analysis_output=analysis_output,
            processing_time_seconds=processing_time_seconds,
            summary=summary,
            tokens_used=tokens_used,
            confidence_score=confidence_score
        )
        db.add(result)
        db.commit()
        db.refresh(result)
        return result
    
    @staticmethod
    def get_by_id(db: Session, result_id: str) -> Optional[AnalysisResult]:
        """Get result by ID"""
        return db.query(AnalysisResult).filter(AnalysisResult.id == result_id).first()
    
    @staticmethod
    def get_by_task_id(db: Session, task_id: str) -> Optional[AnalysisResult]:
        """Get result by task ID"""
        return db.query(AnalysisResult).filter(AnalysisResult.task_id == task_id).first()
    
    @staticmethod
    def list_by_user(db: Session, user_id: str, skip: int = 0, limit: int = 100) -> List[AnalysisResult]:
        """List all results for a user"""
        return db.query(AnalysisResult).filter(AnalysisResult.user_id == user_id).order_by(
            AnalysisResult.created_at.desc()
        ).offset(skip).limit(limit).all()
    
    @staticmethod
    def search_by_query(db: Session, user_id: str, search_term: str, skip: int = 0, limit: int = 100) -> List[AnalysisResult]:
        """Search results by query content"""
        from sqlalchemy import or_
        
        return db.query(AnalysisResult).filter(
            AnalysisResult.user_id == user_id,
            or_(
                AnalysisResult.query.ilike(f"%{search_term}%"),
                AnalysisResult.analysis_output.ilike(f"%{search_term}%")
            )
        ).order_by(AnalysisResult.created_at.desc()).offset(skip).limit(limit).all()
    
    @staticmethod
    def delete(db: Session, result_id: str) -> bool:
        """Delete a result"""
        result = db.query(AnalysisResult).filter(AnalysisResult.id == result_id).first()
        if result:
            db.delete(result)
            db.commit()
            return True
        return False
