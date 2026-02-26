"""
Configuration settings for Financial Document Analyzer
"""

import os
from dotenv import load_dotenv

load_dotenv()

# Database Configuration
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./financial_analyzer.db"
)

# For production, use PostgreSQL:
# DATABASE_URL = "postgresql://user:password@localhost/financial_analyzer"

SQL_ECHO = os.getenv("SQL_ECHO", "False") == "True"

# Redis Configuration
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

# Celery Configuration
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", f"{REDIS_URL}/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", f"{REDIS_URL}/1")

# Task Configuration
TASK_TIME_LIMIT = 30 * 60  # 30 minutes hard limit
TASK_SOFT_TIME_LIMIT = 25 * 60  # 25 minutes soft limit
MAX_RETRIES = 3
RESULT_EXPIRES = 3600  # 1 hour

# File Upload Configuration
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB
ALLOWED_EXTENSIONS = {'.pdf', '.txt', '.docx', '.xlsx'}
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "data")

# API Configuration
API_TITLE = "Financial Document Analyzer"
API_VERSION = "2.0.0"
API_DESCRIPTION = "Asynchronous document analysis with queue worker and database"

# CORS Configuration
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")

# LLM Configuration
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0"))

# Logging Configuration
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE = os.getenv("LOG_FILE", "financial_analyzer.log")

# Environment
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
DEBUG = ENVIRONMENT == "development"

# Pagination
DEFAULT_PAGE_SIZE = 100
MAX_PAGE_SIZE = 1000

# Cleanup Configuration
CLEANUP_DAYS = int(os.getenv("CLEANUP_DAYS", "30"))
CLEANUP_SCHEDULE = os.getenv("CLEANUP_SCHEDULE", "daily")  # daily, weekly, monthly
