"""
Quick Reference: System Commands
"""

# QUICK_REFERENCE.md

## 🚀 Quick Start

### 1. Development Setup (One-time)
```bash
# Clone and navigate to project
cd financial-document-analyzer-debug

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env
```

### 2. Start Development Environment

**Option A: Docker Compose (Recommended)**
```bash
docker-compose up -d
# Services: API (8000), Redis, PostgreSQL, Worker, Flower (5555)
```

**Option B: Local Services**
```bash
# Terminal 1: Redis
redis-server

# Terminal 2: FastAPI
uvicorn main:app --reload

# Terminal 3: Celery Worker
celery -A celery_app worker --loglevel=info

# Terminal 4: Flower (optional)
celery -A celery_app flower
```

### 3. Test the System

```bash
# Health check
curl http://localhost:8000/

# Submit analysis
curl -X POST http://localhost:8000/analyze \
  -F "file=@sample.pdf" \
  -F "query=Analyze risks" \
  -F "user_id=test_user"

# Get task progress
curl http://localhost:8000/tasks/{task_id}/progress

# View monitoring dashboard
open http://localhost:5555  # Flower
```

---

## 📊 Common Commands

### Database

```bash
# Initialize database
python -c "from database import init_db; init_db()"

# Query tasks
sqlite3 financial_analyzer.db "SELECT * FROM analysis_tasks LIMIT 10;"

# Check results
sqlite3 financial_analyzer.db "SELECT filename, processing_time_seconds FROM analysis_results;"

# Reset database (WARNING: Deletes all data)
rm financial_analyzer.db
python -c "from database import init_db; init_db()"
```

### Redis

```bash
# Check connection
redis-cli ping

# View queues
redis-cli LLEN celery  # Main queue length
redis-cli KEYS "*"     # All Redis keys

# Flush Redis (WARNING: Deletes all queued tasks)
redis-cli FLUSHALL

# Monitor Redis in real-time
redis-cli MONITOR
```

### Celery Worker

```bash
# Start worker
celery -A celery_app worker --loglevel=info

# Start worker with concurrency
celery -A celery_app worker --concurrency=4 --loglevel=info

# Start worker with memory limit
celery -A celery_app worker --max-memory-per-child=512000

# Inspect active tasks
celery -A celery_app inspect active

# Inspect reserved tasks
celery -A celery_app inspect reserved

# Inspect worker stats
celery -A celery_app inspect stats

# Purge all tasks (WARNING)
celery -A celery_app purge

# Revoke specific task
celery -A celery_app revoke TASK_ID
```

### Celery Beat (Scheduler)

```bash
# Start beat scheduler
celery -A celery_app beat --loglevel=info

# Start with persistent schedule
celery -A celery_app beat --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

### Flower Monitoring

```bash
# Start Flower
celery -A celery_app flower

# Access dashboard
open http://localhost:5555

# View specific task
curl http://localhost:5555/api/tasks/{task_id}
```

### API Testing

```bash
# Create user
curl -X POST http://localhost:8000/users/ \
  -H "Content-Type: application/json" \
  -d '{"email":"user@test.com","username":"testuser"}'

# Submit async analysis
curl -X POST http://localhost:8000/analyze \
  -F "file=@document.pdf" \
  -F "query=Analyze financial metrics" \
  -F "user_id=user123"

# Get task status
curl http://localhost:8000/tasks/{task_id}

# Get task progress
curl http://localhost:8000/tasks/{task_id}/progress

# Get analysis results
curl http://localhost:8000/results/user/user123

# Search results
curl -X POST http://localhost:8000/results/search \
  -H "Content-Type: application/json" \
  -d '{"search_term":"revenue","skip":0,"limit":10}' \
  -G -d "user_id=user123"

# Celery task status
curl http://localhost:8000/celery/task/{celery_task_id}

# Trigger maintenance cleanup
curl -X POST http://localhost:8000/maintenance/cleanup?days=30

# Swagger API docs
open http://localhost:8000/docs

# ReDoc API docs
open http://localhost:8000/redoc
```

---

## 🐛 Debugging

### View Application Logs

```bash
# FastAPI logs
tail -f financial_analyzer.log

# Celery worker logs
celery -A celery_app worker --loglevel=debug

# Database query logs
export SQL_ECHO=True
python
>>> from database import engine
>>> engine.echo = True
```

### Check Task Status

```bash
# In Python shell
python
>>> from celery.result import AsyncResult
>>> from celery_app import celery_app
>>> result = AsyncResult('task_id', app=celery_app)
>>> print(result.state)
>>> print(result.info)
```

### Database Inspection

```bash
# Connect to SQLite
sqlite3 financial_analyzer.db

# List tables
.tables

# Check schema
.schema analysis_tasks

# Query data
SELECT * FROM analysis_tasks WHERE status='processing';

# Count records
SELECT COUNT(*) FROM analysis_results;
```

### Test Celery Task Directly

```bash
python
>>> from celery_app import analyze_document_task
>>> task = analyze_document_task.delay(
...     task_id='test-123',
...     user_id='user123',
...     file_path='data/sample.pdf',
...     query='Test query',
...     filename='test.pdf'
... )
>>> print(task.id)
>>> print(task.status)
```

---

## 🔧 Troubleshooting

### Service Won't Start

```bash
# Check port conflicts
lsof -i :8000      # FastAPI
lsof -i :6379      # Redis
lsof -i :5432      # PostgreSQL
lsof -i :5555      # Flower

# Kill and restart
pkill -f "uvicorn"
pkill -f "celery"
pkill -f "redis"
```

### Database Locked

```bash
# For SQLite
rm financial_analyzer.db
python -c "from database import init_db; init_db()"

# For PostgreSQL, reconnect all sessions
# psql -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'financial_analyzer';"
```

### Tasks Not Processing

```bash
# 1. Check worker is running
ps aux | grep celery

# 2. Check Redis connection
redis-cli ping

# 3. Check queue
redis-cli LLEN celery

# 4. Restart worker
pkill -f "celery worker"
celery -A celery_app worker --loglevel=debug

# 5. Check for errors
celery -A celery_app inspect active_queues
```

### Memory Issues

```bash
# Reduce worker concurrency
celery -A celery_app worker --concurrency=2

# Add memory limit
celery -A celery_app worker --max-memory-per-child=256000

# Monitor memory
celery -A celery_app inspect stats
```

---

## 📈 Performance Tuning

```bash
# For high throughput
celery -A celery_app worker \
  --concurrency=8 \
  --prefetch-multiplier=4 \
  --max-tasks-per-child=1000

# For low latency
celery -A celery_app worker \
  --concurrency=2 \
  --prefetch-multiplier=1 \
  --max-tasks-per-child=100

# For memory-constrained
celery -A celery_app worker \
  --concurrency=1 \
  --max-memory-per-child=256000 \
  --time-limit=300
```

---

## 🚀 Deployment

### Docker Compose

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down

# Reset everything
docker-compose down -v
```

### Kubernetes

```bash
# Deploy
kubectl apply -f k8s/

# Check status
kubectl get pods
kubectl get services

# View logs
kubectl logs -f deployment/financial-analyzer-api

# Scale workers
kubectl scale deployment financial-analyzer-worker --replicas=5
```

---

## 📋 Health Checks

```bash
# System health
curl http://localhost:8000/

# Database connectivity
python -c "from database import SessionLocal; SessionLocal().connection()"

# Redis connectivity
redis-cli ping

# Worker availability
celery -A celery_app inspect active

# API responsiveness
curl -w "@curl-format.txt" http://localhost:8000/
```

---

## 🔒 Security Checks

```bash
# Check for exposed secrets
grep -r "password" --include="*.py" .
grep -r "secret" --include="*.py" .

# Verify .env not tracked
git check-ignore -v .env

# Check dependencies for vulnerabilities
pip install safety
safety check

# OWASP dependency check
npm install -g retire
retire --jspath ./
```

---

## 📚 Documentation

- **Architecture**: [QUEUE_INTEGRATION.md](QUEUE_INTEGRATION.md)
- **Migration**: [MIGRATION_GUIDE.md](MIGRATION_GUIDE.md)
- **Bug Fixes**: [BUG_FIXES.md](BUG_FIXES.md)
- **API Docs**: http://localhost:8000/docs
- **Celery Docs**: https://docs.celeryproject.org/
- **FastAPI Docs**: https://fastapi.tiangolo.com/
