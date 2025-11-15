#!/usr/bin/env python3
"""Test script to diagnose upload issues."""
import requests
import sys
import os

BACKEND_URL = "http://localhost:8000"

def test_upload():
    """Test file upload endpoint."""
    print("Testing file upload endpoint...")
    print(f"Backend URL: {BACKEND_URL}\n")
    
    # Create a test file
    test_file_content = b"test,data,here\n1,2,3\n4,5,6"
    test_file = ("test.csv", test_file_content, "text/csv")
    
    try:
        # Test upload
        print("Uploading test file...")
        response = requests.post(
            f"{BACKEND_URL}/flow/upload-entry",
            files={"file": test_file},
            headers={"Origin": "http://localhost:5173"},
            timeout=10
        )
        
        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            print("✓ Upload successful!")
            print(f"Response: {response.json()}")
            return True
        else:
            print(f"✗ Upload failed with status {response.status_code}")
            print(f"Response: {response.text}")
            try:
                error_data = response.json()
                print(f"Error detail: {error_data.get('detail', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text[:500]}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to backend. Is it running?")
        print("   Start backend with: python run.py")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_upload()
    sys.exit(0 if success else 1)

