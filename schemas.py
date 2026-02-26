"""
Pydantic schemas for API request/response validation
"""

from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List
from datetime import datetime
from enum import Enum


class TaskStatusEnum(str, Enum):
    """Task status enumeration"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# User Schemas
class UserBase(BaseModel):
    """Base user schema"""
    email: EmailStr
    username: str


class UserCreate(UserBase):
    """User creation schema"""
    pass


class UserResponse(UserBase):
    """User response schema"""
    id: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# Analysis Task Schemas
class AnalysisTaskBase(BaseModel):
    """Base analysis task schema"""
    filename: str
    query: str = Field(default="Analyze this financial document for investment insights")


class AnalysisTaskCreate(AnalysisTaskBase):
    """Analysis task creation schema"""
    pass


class AnalysisTaskResponse(AnalysisTaskBase):
    """Analysis task response schema"""
    id: str
    user_id: str
    status: TaskStatusEnum
    celery_task_id: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    retry_count: int
    
    class Config:
        from_attributes = True


class TaskProgressResponse(BaseModel):
    """Task progress response schema"""
    task_id: str
    status: TaskStatusEnum
    progress: int = Field(default=0, ge=0, le=100)
    celery_task_id: Optional[str] = None
    error_message: Optional[str] = None
    estimated_time_remaining: Optional[float] = None


# Analysis Result Schemas
class AnalysisResultBase(BaseModel):
    """Base analysis result schema"""
    filename: str
    query: str
    analysis_output: str


class AnalysisResultCreate(AnalysisResultBase):
    """Analysis result creation schema"""
    processing_time_seconds: float
    summary: Optional[str] = None
    tokens_used: Optional[int] = None
    confidence_score: Optional[float] = None


class AnalysisResultResponse(AnalysisResultBase):
    """Analysis result response schema"""
    id: str
    task_id: str
    user_id: str
    processing_time_seconds: float
    summary: Optional[str] = None
    tokens_used: Optional[int] = None
    confidence_score: Optional[float] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class AnalysisResultSummary(BaseModel):
    """Analysis result summary schema (lightweight)"""
    id: str
    task_id: str
    filename: str
    query: str
    summary: Optional[str] = None
    processing_time_seconds: float
    confidence_score: Optional[float] = None
    created_at: datetime


# Queue/Celery Schemas
class SubmitAnalysisRequest(BaseModel):
    """Request schema for submitting analysis"""
    query: str = Field(default="Analyze this financial document for investment insights")
    filename: str


class SubmitAnalysisResponse(BaseModel):
    """Response schema for analysis submission"""
    task_id: str
    status: TaskStatusEnum = TaskStatusEnum.PENDING
    message: str
    created_at: datetime


class CeleryTaskStatusResponse(BaseModel):
    """Celery task status response"""
    celery_task_id: str
    state: str  # PENDING, PROGRESS, SUCCESS, FAILURE
    current: Optional[int] = None
    total: Optional[int] = None
    status: Optional[str] = None
    result: Optional[dict] = None


# Batch Operations
class BatchAnalysisRequest(BaseModel):
    """Batch analysis request"""
    documents: List[SubmitAnalysisRequest]


class BatchAnalysisResponse(BaseModel):
    """Batch analysis response"""
    batch_id: str
    task_count: int
    tasks: List[AnalysisTaskResponse]


# Pagination
class PaginationParams(BaseModel):
    """Pagination parameters"""
    skip: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=1000)


class PaginatedResponse(BaseModel):
    """Generic paginated response"""
    total: int
    skip: int
    limit: int
    items: List[dict]


# Search/Filter
class AnalysisSearchRequest(BaseModel):
    """Analysis search request"""
    search_term: Optional[str] = None
    status: Optional[TaskStatusEnum] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    skip: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=1000)


# Error Response
class ErrorResponse(BaseModel):
    """Error response schema"""
    detail: str
    error_code: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    request_id: Optional[str] = None
