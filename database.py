"""
Database configuration and models for Financial Document Analyzer
"""

import os
from datetime import datetime
from sqlalchemy import create_engine, Column, String, Text, DateTime, Float, Integer, Boolean, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship

# Database setup
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./financial_analyzer.db")

# Create engine
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
    echo=os.getenv("SQL_ECHO", "False") == "True"
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()


# Database Models
class User(Base):
    """User model for storing user information"""
    __tablename__ = "users"
    
    id = Column(String, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    username = Column(String, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    analysis_results = relationship("AnalysisResult", back_populates="user", cascade="all, delete-orphan")


class AnalysisTask(Base):
    """Model for tracking analysis tasks in the queue"""
    __tablename__ = "analysis_tasks"
    
    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), index=True)
    filename = Column(String)
    query = Column(Text)
    
    # Task status: pending, processing, completed, failed
    status = Column(String, default="pending", index=True)
    
    # Queue information
    celery_task_id = Column(String, unique=True, nullable=True, index=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    # Error handling
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    
    # Relationships
    result = relationship("AnalysisResult", uselist=False, back_populates="task", cascade="all, delete-orphan")


class AnalysisResult(Base):
    """Model for storing analysis results"""
    __tablename__ = "analysis_results"
    
    id = Column(String, primary_key=True, index=True)
    task_id = Column(String, ForeignKey("analysis_tasks.id"), index=True)
    user_id = Column(String, ForeignKey("users.id"), index=True)
    
    # Document info
    filename = Column(String)
    query = Column(Text)
    
    # Analysis results
    analysis_output = Column(Text)
    summary = Column(Text, nullable=True)
    
    # Metadata
    processing_time_seconds = Column(Float)
    tokens_used = Column(Integer, nullable=True)
    confidence_score = Column(Float, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    task = relationship("AnalysisTask", back_populates="result")
    user = relationship("User", back_populates="analysis_results")


# Create all tables
def init_db():
    """Initialize database tables"""
    Base.metadata.create_all(bind=engine)


# Dependency function for FastAPI
def get_db():
    """Get database session for FastAPI dependency injection"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
