#!/usr/bin/env python3
"""Quick script to check if backend is running and CORS is configured."""
import requests
import sys

BACKEND_URL = "http://localhost:8000"

def check_backend():
    """Check if backend is running and CORS is working."""
    print("Checking backend status...")
    print(f"Backend URL: {BACKEND_URL}\n")
    
    # Check health endpoint
    try:
        response = requests.get(f"{BACKEND_URL}/health", timeout=2)
        if response.status_code == 200:
            print("✓ Backend is running")
            print(f"  Response: {response.json()}")
        else:
            print(f"⚠️  Backend responded with status {response.status_code}")
    except requests.exceptions.ConnectionError:
        print("❌ Backend is not running or not accessible")
        print("   Please start the backend server:")
        print("   cd backend && python -m uvicorn app.main:app --reload")
        return False
    except Exception as e:
        print(f"❌ Error checking backend: {e}")
        return False
    
    print()
    
    # Check CORS test endpoint
    try:
        response = requests.get(f"{BACKEND_URL}/cors-test", timeout=2)
        if response.status_code == 200:
            print("✓ CORS test endpoint is accessible")
            data = response.json()
            print(f"  Message: {data.get('message')}")
            print(f"  CORS Origins: {data.get('cors_origins')}")
        else:
            print(f"⚠️  CORS test endpoint returned status {response.status_code}")
    except Exception as e:
        print(f"⚠️  Error checking CORS: {e}")
    
    print()
    
    # Check CORS headers
    try:
        response = requests.options(
            f"{BACKEND_URL}/flow/upload-entry",
            headers={"Origin": "http://localhost:5173"},
            timeout=2
        )
        cors_origin = response.headers.get("Access-Control-Allow-Origin")
        if cors_origin:
            print(f"✓ CORS headers present")
            print(f"  Access-Control-Allow-Origin: {cors_origin}")
        else:
            print("⚠️  CORS headers not found in OPTIONS response")
    except Exception as e:
        print(f"⚠️  Error checking CORS headers: {e}")
    
    print()
    print("=" * 60)
    print("If backend is not running, restart it with:")
    print("  python run.py")
    print("  or")
    print("  cd backend && python -m uvicorn app.main:app --reload")
    print("=" * 60)
    
    return True

if __name__ == "__main__":
    try:
        check_backend()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(0)

