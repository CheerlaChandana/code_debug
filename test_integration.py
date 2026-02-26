"""
Test script to validate the queue worker and database integration
Run with: python test_integration.py
"""

import requests
import json
import time
import sqlite3
from pathlib import Path

# Configuration
API_URL = "http://localhost:8000"
TIMEOUT = 5

class bcolors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def print_section(title):
    print(f"\n{bcolors.HEADER}{bcolors.BOLD}{'='*60}{bcolors.ENDC}")
    print(f"{bcolors.HEADER}{bcolors.BOLD}{title}{bcolors.ENDC}")
    print(f"{bcolors.HEADER}{bcolors.BOLD}{'='*60}{bcolors.ENDC}\n")

def test_api_health():
    """Test if API is running"""
    print_section("1. Testing API Health")
    try:
        response = requests.get(f"{API_URL}/", timeout=TIMEOUT)
        if response.status_code == 200:
            print(f"{bcolors.OKGREEN}✓ API is running{bcolors.ENDC}")
            print(f"  Response: {response.json()}")
            return True
        else:
            print(f"{bcolors.FAIL}✗ API returned status {response.status_code}{bcolors.ENDC}")
            return False
    except requests.exceptions.ConnectionError:
        print(f"{bcolors.FAIL}✗ Cannot connect to API at {API_URL}{bcolors.ENDC}")
        print(f"  Make sure FastAPI server is running: uvicorn main:app --reload")
        return False
    except Exception as e:
        print(f"{bcolors.FAIL}✗ Error: {str(e)}{bcolors.ENDC}")
        return False

def test_database():
    """Test if database exists and tables are created"""
    print_section("2. Testing Database")
    db_path = Path("financial_analyzer.db")
    
    if not db_path.exists():
        print(f"{bcolors.WARNING}⚠ Database file not found at {db_path}{bcolors.ENDC}")
        print(f"  Run: python -c \"from database import init_db; init_db()\"")
        return False
    
    try:
        conn = sqlite3.connect("financial_analyzer.db")
        cursor = conn.cursor()
        
        # Check tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        table_names = [t[0] for t in tables]
        
        required_tables = {'users', 'analysis_tasks', 'analysis_results'}
        existing_tables = set(table_names)
        
        if required_tables.issubset(existing_tables):
            print(f"{bcolors.OKGREEN}✓ All required tables exist{bcolors.ENDC}")
            for table in required_tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table};")
                count = cursor.fetchone()[0]
                print(f"  - {table}: {count} records")
            conn.close()
            return True
        else:
            missing = required_tables - existing_tables
            print(f"{bcolors.FAIL}✗ Missing tables: {missing}{bcolors.ENDC}")
            conn.close()
            return False
    except Exception as e:
        print(f"{bcolors.FAIL}✗ Database error: {str(e)}{bcolors.ENDC}")
        return False

def test_user_creation():
    """Test user creation endpoint"""
    print_section("3. Testing User Creation")
    
    user_data = {
        "email": f"test_user_{int(time.time())}@example.com",
        "username": f"testuser_{int(time.time())}"
    }
    
    try:
        response = requests.post(
            f"{API_URL}/users/",
            json=user_data,
            timeout=TIMEOUT
        )
        
        if response.status_code == 200:
            user = response.json()
            print(f"{bcolors.OKGREEN}✓ User created successfully{bcolors.ENDC}")
            print(f"  ID: {user['id']}")
            print(f"  Email: {user['email']}")
            return user['id']
        else:
            print(f"{bcolors.FAIL}✗ Failed to create user: {response.status_code}{bcolors.ENDC}")
            print(f"  Response: {response.text}")
            return None
    except Exception as e:
        print(f"{bcolors.FAIL}✗ Error: {str(e)}{bcolors.ENDC}")
        return None

def test_task_submission(user_id):
    """Test task submission"""
    print_section("4. Testing Task Submission (Async)")
    
    # Create a test file
    test_file_path = "test_document.txt"
    with open(test_file_path, "w") as f:
        f.write("Sample financial document for testing")
    
    try:
        with open(test_file_path, "rb") as f:
            response = requests.post(
                f"{API_URL}/analyze",
                files={"file": f},
                data={
                    "query": "Test analysis query",
                    "user_id": user_id
                },
                timeout=TIMEOUT
            )
        
        if response.status_code == 200:
            task = response.json()
            print(f"{bcolors.OKGREEN}✓ Task submitted successfully{bcolors.ENDC}")
            print(f"  Task ID: {task['task_id']}")
            print(f"  Status: {task['status']}")
            print(f"  Message: {task['message']}")
            return task['task_id']
        else:
            print(f"{bcolors.FAIL}✗ Failed to submit task: {response.status_code}{bcolors.ENDC}")
            print(f"  Response: {response.text}")
            return None
    except Exception as e:
        print(f"{bcolors.FAIL}✗ Error: {str(e)}{bcolors.ENDC}")
        return None
    finally:
        # Cleanup test file
        if Path(test_file_path).exists():
            Path(test_file_path).unlink()

def test_task_progress(task_id):
    """Test task progress endpoint"""
    print_section("5. Testing Task Progress")
    
    try:
        response = requests.get(
            f"{API_URL}/tasks/{task_id}/progress",
            timeout=TIMEOUT
        )
        
        if response.status_code == 200:
            progress = response.json()
            print(f"{bcolors.OKGREEN}✓ Progress retrieved successfully{bcolors.ENDC}")
            print(f"  Task ID: {progress['task_id']}")
            print(f"  Status: {progress['status']}")
            print(f"  Progress: {progress['progress']}%")
            return True
        else:
            print(f"{bcolors.FAIL}✗ Failed to get progress: {response.status_code}{bcolors.ENDC}")
            return False
    except Exception as e:
        print(f"{bcolors.FAIL}✗ Error: {str(e)}{bcolors.ENDC}")
        return False

def test_task_details(task_id):
    """Test task details endpoint"""
    print_section("6. Testing Task Details")
    
    try:
        response = requests.get(
            f"{API_URL}/tasks/{task_id}",
            timeout=TIMEOUT
        )
        
        if response.status_code == 200:
            task = response.json()
            print(f"{bcolors.OKGREEN}✓ Task details retrieved successfully{bcolors.ENDC}")
            print(f"  ID: {task['id']}")
            print(f"  Status: {task['status']}")
            print(f"  Created at: {task['created_at']}")
            return True
        else:
            print(f"{bcolors.FAIL}✗ Failed to get task details: {response.status_code}{bcolors.ENDC}")
            return False
    except Exception as e:
        print(f"{bcolors.FAIL}✗ Error: {str(e)}{bcolors.ENDC}")
        return False

def test_user_tasks(user_id):
    """Test user tasks endpoint"""
    print_section("7. Testing User Tasks")
    
    try:
        response = requests.get(
            f"{API_URL}/tasks/user/{user_id}",
            timeout=TIMEOUT
        )
        
        if response.status_code == 200:
            tasks = response.json()
            print(f"{bcolors.OKGREEN}✓ User tasks retrieved successfully{bcolors.ENDC}")
            print(f"  Total tasks: {len(tasks)}")
            if tasks:
                for i, task in enumerate(tasks[:3]):
                    print(f"    {i+1}. {task['id']} - {task['status']}")
            return True
        else:
            print(f"{bcolors.FAIL}✗ Failed to get user tasks: {response.status_code}{bcolors.ENDC}")
            return False
    except Exception as e:
        print(f"{bcolors.FAIL}✗ Error: {str(e)}{bcolors.ENDC}")
        return False

def test_api_documentation():
    """Test if API documentation is available"""
    print_section("8. Testing API Documentation")
    
    try:
        response = requests.get(
            f"{API_URL}/docs",
            timeout=TIMEOUT
        )
        
        if response.status_code == 200:
            print(f"{bcolors.OKGREEN}✓ Swagger documentation available{bcolors.ENDC}")
            print(f"  Access at: {API_URL}/docs")
            return True
        else:
            print(f"{bcolors.WARNING}⚠ Swagger documentation returned {response.status_code}{bcolors.ENDC}")
            return False
    except Exception as e:
        print(f"{bcolors.WARNING}⚠ Error: {str(e)}{bcolors.ENDC}")
        return False

def run_all_tests():
    """Run all tests"""
    print(f"\n{bcolors.BOLD}{bcolors.OKCYAN}")
    print("╔═══════════════════════════════════════════════════════════╗")
    print("║  Financial Document Analyzer - Integration Test Suite    ║")
    print("╚═══════════════════════════════════════════════════════════╝")
    print(f"{bcolors.ENDC}")
    
    results = {}
    
    # Test API health
    if not test_api_health():
        print(f"\n{bcolors.FAIL}Cannot proceed without API running{bcolors.ENDC}")
        return
    
    # Test database
    results['database'] = test_database()
    
    # Test user creation
    user_id = test_user_creation()
    results['user_creation'] = user_id is not None
    
    if user_id:
        # Test task submission
        task_id = test_task_submission(user_id)
        results['task_submission'] = task_id is not None
        
        if task_id:
            # Test task progress
            results['task_progress'] = test_task_progress(task_id)
            
            # Test task details
            results['task_details'] = test_task_details(task_id)
        
        # Test user tasks
        results['user_tasks'] = test_user_tasks(user_id)
    
    # Test API documentation
    results['api_docs'] = test_api_documentation()
    
    # Print summary
    print_section("Test Summary")
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for test_name, passed_flag in results.items():
        status = f"{bcolors.OKGREEN}✓ PASS{bcolors.ENDC}" if passed_flag else f"{bcolors.FAIL}✗ FAIL{bcolors.ENDC}"
        print(f"  {test_name.replace('_', ' ').title():30s} {status}")
    
    print(f"\n{bcolors.BOLD}Results: {passed}/{total} tests passed{bcolors.ENDC}")
    
    if passed == total:
        print(f"{bcolors.OKGREEN}✓ All tests passed! System is ready.{bcolors.ENDC}")
    else:
        print(f"{bcolors.WARNING}⚠ Some tests failed. Check the output above.{bcolors.ENDC}")

if __name__ == "__main__":
    run_all_tests()
