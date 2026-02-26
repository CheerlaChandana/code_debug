# Financial Document Analyzer - Queue Worker & Database Integration

Enhanced Financial Document Analyzer with asynchronous task processing, queue management, and persistent database storage.

## 🚀 New Features

### 1. **Asynchronous Task Processing (Celery)**
- Submit documents for background processing
- Track task progress in real-time
- Automatic retry mechanism with exponential backoff
- Task timeout handling (soft and hard limits)

### 2. **Queue Worker Model (Redis/Celery)**
- Redis as message broker
- Multiple concurrent worker processes
- Task priority queues
- Batch processing support
- Celery Beat for scheduled tasks

### 3. **Database Integration (SQLAlchemy)**
- PostgreSQL/SQLite support
- User management system
- Analysis task tracking
- Results persistence and search
- Audit trails with timestamps

### 4. **Enhanced API Endpoints**

#### User Management
```
POST   /users/                    # Create user
GET    /users/{user_id}          # Get user
GET    /users/                   # List users
```

#### Asynchronous Analysis
```
POST   /analyze                  # Submit document (async - returns task_id)
GET    /tasks/{task_id}          # Get task details
GET    /tasks/{task_id}/progress # Get progress with Celery status
GET    /tasks/user/{user_id}     # List user's tasks
GET    /tasks/status/{status}    # Filter by status
```

#### Results Management
```
GET    /results/{result_id}      # Get result
GET    /results/task/{task_id}   # Get result by task
GET    /results/user/{user_id}   # List user results
POST   /results/search           # Search results
DELETE /results/{result_id}      # Delete result
```

#### Batch Operations
```
POST   /batch/analyze            # Submit multiple documents
```

#### Monitoring
```
GET    /celery/task/{celery_task_id}  # Get Celery task status
POST   /celery/purge                  # Purge queue
POST   /maintenance/cleanup           # Cleanup old data
```

#### Legacy Endpoint
```
POST   /analyze/sync             # Synchronous analysis (blocking)
```

## 📊 Database Schema

### Users Table
- `id` (UUID, PK)
- `email` (unique)
- `username` (unique)
- `is_active` (boolean)
- `created_at`, `updated_at` (timestamps)

### Analysis Tasks Table
- `id` (UUID, PK)
- `user_id` (FK to Users)
- `filename`, `query` (text)
- `status` (pending/processing/completed/failed)
- `celery_task_id` (linked to Celery)
- `error_message`, `retry_count`
- `created_at`, `started_at`, `completed_at`

### Analysis Results Table
- `id` (UUID, PK)
- `task_id` (FK to AnalysisTasks)
- `user_id` (FK to Users)
- `analysis_output`, `summary`
- `processing_time_seconds`
- `tokens_used`, `confidence_score`
- `created_at`, `updated_at`

## 🔧 Setup Instructions

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Set Environment Variables
```bash
# Create .env file
DATABASE_URL=postgresql://user:password@localhost/financial_analyzer
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1
ENVIRONMENT=production
LLM_MODEL=gpt-4
```

### 3. Start Redis Server
```bash
# On Windows with WSL or Docker
docker run -d -p 6379:6379 redis:7-alpine

# Or install locally
redis-server
```

### 4. Initialize Database
```bash
python -c "from database import init_db; init_db()"
```

### 5. Start FastAPI Server
```bash
uvicorn main:app --reload
```

### 6. Start Celery Worker (in separate terminal)
```bash
celery -A celery_app worker --loglevel=info
```

### 7. Start Celery Beat (optional - for scheduled tasks)
```bash
celery -A celery_app beat --loglevel=info
```

### 8. Monitor with Flower (optional)
```bash
celery -A celery_app flower
# Access at http://localhost:5555
```

## 🐳 Docker Deployment

### Start All Services
```bash
docker-compose up -d
```

### Services
- **API**: http://localhost:8000
- **Flower Monitoring**: http://localhost:5555
- **PostgreSQL**: localhost:5432
- **Redis**: localhost:6379

### View Logs
```bash
docker-compose logs -f api
docker-compose logs -f worker
docker-compose logs -f beat
```

### Stop Services
```bash
docker-compose down -v
```

## 📝 API Usage Examples

### Submit Analysis (Async)
```bash
curl -X POST http://localhost:8000/analyze \
  -F "file=@document.pdf" \
  -F "query=Analyze investment risks" \
  -F "user_id=user123"

# Returns:
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "pending",
  "message": "Analysis queued for processing...",
  "created_at": "2026-02-26T10:30:00"
}
```

### Check Progress
```bash
curl http://localhost:8000/tasks/550e8400-e29b-41d4-a716-446655440000/progress

# Returns:
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "processing",
  "progress": 50,
  "celery_task_id": "...",
  "error_message": null
}
```

### Get Results
```bash
curl http://localhost:8000/results/user/user123

# Returns:
{
  "total": 5,
  "items": [
    {
      "id": "...",
      "task_id": "...",
      "filename": "document.pdf",
      "summary": "High investment risk...",
      "processing_time_seconds": 45.2,
      "created_at": "2026-02-26T10:35:00"
    }
  ]
}
```

### Batch Analysis
```bash
curl -X POST http://localhost:8000/batch/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "documents": [
      {"filename": "doc1.pdf", "query": "Risk analysis"},
      {"filename": "doc2.pdf", "query": "Opportunity analysis"}
    ]
  }' \
  -F "user_id=user123"
```

## 🔄 Task Lifecycle

1. **Submission**: Document submitted → Task created (PENDING)
2. **Queued**: Task sent to Celery queue → Awaiting worker
3. **Processing**: Worker picks up task (PROCESSING) → Analysis runs
4. **Completion**: Result saved to DB (COMPLETED) → Result stored
5. **Failure**: Error occurs → Retry or mark FAILED → Error logged

## ⚙️ Configuration Options

See `config.py` for all configurable settings:
- Database connection strings
- Redis/Celery settings
- Task timeouts and retries
- File upload limits
- LLM model selection
- Cleanup schedules

## 📊 Monitoring & Observability

### Task Monitoring
- **Flower**: http://localhost:5555 (Web UI)
- **Celery Events**: Real-time task tracking
- **Database Queries**: SQL logging available

### Logging
- Log level: `LOG_LEVEL` env variable
- Log file: `financial_analyzer.log`
- FastAPI access logs included

## 🧹 Maintenance

### Automatic Cleanup
Scheduled task (via Celery Beat) cleans old records:
- Keeps results for 30 days (configurable)
- Removes failed tasks without results
- Runs daily at 2 AM

### Manual Cleanup
```bash
curl -X POST http://localhost:8000/maintenance/cleanup?days=30
```

## 🔐 Security Notes

1. Use environment variables for secrets (API keys, DB passwords)
2. Enable authentication/authorization before production
3. Validate file uploads (size, type, content)
4. Use HTTPS in production
5. Implement rate limiting
6. Set appropriate CORS policies

## 🚨 Troubleshooting

### Redis Connection Error
```
Check if Redis is running: redis-cli ping
Should return: PONG
```

### Database Connection Error
```
Verify DATABASE_URL is correct
Test connection: psql $DATABASE_URL
```

### Tasks Not Processing
```
Check worker is running: celery -A celery_app inspect active
Check queue: celery -A celery_app inspect reserved
View worker logs: celery -A celery_app worker --loglevel=debug
```

### Memory Issues
```
Reduce worker concurrency: celery -A celery_app worker --concurrency=2
Increase task soft time limit: TASK_SOFT_TIME_LIMIT in config
```

## 📚 Architecture Diagram

```
┌─────────────┐
│   Client    │
└──────┬──────┘
       │
       ▼
┌─────────────────┐         ┌──────────────┐
│   FastAPI API   │◄────────┤  PostgreSQL  │
│                 │         │   Database   │
└────────┬────────┘         └──────────────┘
         │
         ▼
    ┌─────────────┐
    │    Redis    │ (Message Broker)
    └──────┬──────┘
           │
      ┌────┴─────┬────────┬──────────┐
      ▼          ▼        ▼          ▼
   ┌──────┐  ┌──────┐ ┌───────┐ ┌────────┐
   │Worker│  │Worker│ │ Beat  │ │ Flower │
   │  #1  │  │  #2  │ │ Sched │ │Monitor │
   └──────┘  └──────┘ └───────┘ └────────┘
```

## 📄 Files Added/Modified

**New Files:**
- `database.py` - SQLAlchemy models & database setup
- `crud.py` - Database CRUD operations
- `celery_app.py` - Celery configuration & tasks
- `schemas.py` - Pydantic validation schemas
- `config.py` - Configuration settings
- `worker.py` - Worker startup script
- `docker-compose.yml` - Multi-container orchestration
- `Dockerfile` - Container image definition
- `QUEUE_INTEGRATION.md` - This documentation

**Modified Files:**
- `main.py` - Enhanced with async endpoints, database integration
- `requirements.txt` - Added queue and database dependencies

## 🤝 Next Steps

1. ✅ Implement authentication/authorization
2. ✅ Add request rate limiting
3. ✅ Set up comprehensive logging & monitoring
4. ✅ Create frontend dashboard for monitoring
5. ✅ Add WebSocket support for real-time progress
6. ✅ Implement caching layer (Redis)
7. ✅ Add API versioning
8. ✅ Create automated backup system

## 📞 Support

For issues or questions, please refer to:
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Celery Documentation](https://docs.celeryproject.org/)
- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
- [Redis Documentation](https://redis.io/documentation)
