#!/usr/bin/env python3
"""
Run script for Tor Traffic Correlation System.
Starts all services: Backend, Frontend, and ML Service.
"""
import os
import sys
import subprocess
import signal
import time
import socket
from pathlib import Path

# Project root directory
PROJECT_ROOT = Path(__file__).parent.absolute()
BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
ML_SERVICE_DIR = PROJECT_ROOT / "mock_ml_service"

# Process references
processes = []

# Ports used by services
PORTS = {
    "backend": 8000,
    "frontend": 5173,
    "ml_service": 5001
}


def is_port_in_use(port: int) -> bool:
    """Check if a port is already in use."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(('localhost', port))
            return False
        except OSError:
            return True


def kill_process_on_port(port: int, service_name: str) -> bool:
    """Kill process using a specific port. Returns True if successful."""
    try:
        if sys.platform == "win32":
            # Windows
            result = subprocess.run(
                ["netstat", "-ano"],
                capture_output=True,
                text=True
            )
            killed = False
            for line in result.stdout.split('\n'):
                if f':{port}' in line and 'LISTENING' in line:
                    parts = line.split()
                    if len(parts) > 0:
                        pid = parts[-1]
                        kill_result = subprocess.run(
                            ["taskkill", "/F", "/PID", pid], 
                            capture_output=True,
                            check=False
                        )
                        if kill_result.returncode == 0:
                            print(f"   ✓ Killed process {pid} on port {port}")
                            killed = True
            return killed
        else:
            # Linux/Mac - try multiple methods
            killed = False
            
            # Method 1: lsof (most reliable on Mac/Linux)
            try:
                result = subprocess.run(
                    ["lsof", "-ti", f":{port}"],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if result.returncode == 0 and result.stdout.strip():
                    pids = result.stdout.strip().split('\n')
                    for pid in pids:
                        if pid.strip():
                            try:
                                kill_result = subprocess.run(
                                    ["kill", "-9", pid.strip()], 
                                    capture_output=True, 
                                    check=False,
                                    timeout=5
                                )
                                if kill_result.returncode == 0:
                                    print(f"   ✓ Killed process {pid.strip()} on port {port}")
                                    killed = True
                            except Exception:
                                pass
            except (FileNotFoundError, subprocess.TimeoutExpired):
                pass
            
            # Method 2: Try using fuser (Linux)
            if not killed:
                try:
                    result = subprocess.run(
                        ["fuser", "-k", f"{port}/tcp"],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    if result.returncode == 0:
                        print(f"   ✓ Freed port {port} using fuser")
                        killed = True
                except (FileNotFoundError, subprocess.TimeoutExpired):
                    pass
            
            # Method 3: Try using pkill with port (less reliable)
            if not killed:
                try:
                    # This is a fallback - might not work on all systems
                    result = subprocess.run(
                        ["pkill", "-f", f":{port}"],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    if result.returncode == 0:
                        print(f"   ✓ Attempted to free port {port}")
                        killed = True
                except (FileNotFoundError, subprocess.TimeoutExpired):
                    pass
            
            return killed
            
    except Exception as e:
        print(f"   ⚠️  Could not kill process on port {port}: {e}")
        return False


def check_and_free_ports(auto_kill: bool = False):
    """Check if ports are in use and free them."""
    print("Checking ports...")
    ports_to_free = []
    
    for service, port in PORTS.items():
        if is_port_in_use(port):
            print(f"⚠️  Port {port} ({service}) is already in use")
            ports_to_free.append((service, port))
    
    if ports_to_free:
        print("Attempting to free ports...")
        freed_ports = []
        failed_ports = []
        
        for service, port in ports_to_free:
            if kill_process_on_port(port, service):
                freed_ports.append((service, port))
            else:
                failed_ports.append((service, port))
            time.sleep(1.5)  # Wait a moment for port to be freed
        
        # Check again after a short delay
        time.sleep(0.5)
        still_in_use = []
        for service, port in ports_to_free:
            if is_port_in_use(port):
                still_in_use.append((service, port))
        
        if still_in_use:
            print("\n⚠️  Warning: Some ports are still in use:")
            for service, port in still_in_use:
                print(f"   • Port {port} ({service})")
            
            if auto_kill:
                print("   Auto-kill mode: Continuing anyway...")
                response = 'y'
            else:
                print("\n   You can:")
                print("   1. Manually stop the processes using these ports")
                print("   2. Continue anyway (may cause conflicts)")
                print("   3. Exit and free ports manually")
                print("   4. Run with --auto-kill flag to skip this prompt")
                print()
                
                # Auto-continue after 5 seconds if no input
                print("   Auto-continuing in 5 seconds... (press Enter to continue now, Ctrl+C to exit)")
                
                try:
                    import threading
                    
                    response_received = threading.Event()
                    user_response = [None]
                    
                    def get_input():
                        try:
                            user_response[0] = input().strip().lower()
                            response_received.set()
                        except:
                            pass
                    
                    input_thread = threading.Thread(target=get_input, daemon=True)
                    input_thread.start()
                    
                    # Wait up to 5 seconds for input
                    if response_received.wait(timeout=5):
                        response = user_response[0] if user_response[0] else 'y'
                    else:
                        response = 'y'
                        print("   (Auto-continuing...)")
                except Exception:
                    # Fallback: simple input without timeout
                    try:
                        response = input("   Continue anyway? (y/n, default: y): ").strip().lower()
                        if not response:
                            response = 'y'
                    except:
                        response = 'y'
            
            if response.lower() not in ['y', 'yes', '']:
                print("   Exiting...")
                sys.exit(1)
        else:
            print("✓ All ports freed successfully")
    else:
        print("✓ All ports are available")
    print()


def check_dependencies():
    """Check if required dependencies are installed."""
    print("Checking dependencies...")
    
    # Check Python
    if sys.version_info < (3, 11):
        print("❌ Python 3.11+ is required")
        return False
    
    # Check Node.js
    try:
        result = subprocess.run(
            ["node", "--version"],
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            print("❌ Node.js is not installed")
            return False
        print(f"✓ Node.js: {result.stdout.strip()}")
    except FileNotFoundError:
        print("❌ Node.js is not installed")
        return False
    
    # Check npm
    try:
        result = subprocess.run(
            ["npm", "--version"],
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            print("❌ npm is not installed")
            return False
        print(f"✓ npm: {result.stdout.strip()}")
    except FileNotFoundError:
        print("❌ npm is not installed")
        return False
    
    return True


def setup_backend():
    """Setup backend virtual environment and dependencies."""
    venv_path = BACKEND_DIR / "venv"
    
    if not venv_path.exists():
        print("Creating backend virtual environment...")
        subprocess.run(
            [sys.executable, "-m", "venv", str(venv_path)],
            check=True
        )
    
    pip = venv_path / "bin" / "pip"
    if sys.platform == "win32":
        pip = venv_path / "Scripts" / "pip.exe"
    
    requirements = BACKEND_DIR / "requirements.txt"
    if requirements.exists():
        print("Installing backend dependencies...")
        result = subprocess.run(
            [str(pip), "install", "-q", "-r", str(requirements)],
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            print(f"⚠️  Warning: Backend dependencies installation had issues")
            print(f"   Error: {result.stderr[:200] if result.stderr else 'Unknown error'}")
            # Continue anyway - dependencies might already be installed


def setup_frontend():
    """Setup frontend dependencies."""
    node_modules = FRONTEND_DIR / "node_modules"
    
    if not node_modules.exists():
        print("Installing frontend dependencies...")
        subprocess.run(
            ["npm", "install"],
            cwd=FRONTEND_DIR,
            check=True
        )


def setup_ml_service():
    """Setup ML service virtual environment and dependencies."""
    venv_path = ML_SERVICE_DIR / "venv"
    
    if not venv_path.exists():
        print("Creating ML service virtual environment...")
        subprocess.run(
            [sys.executable, "-m", "venv", str(venv_path)],
            check=True
        )
    
    pip = venv_path / "bin" / "pip"
    if sys.platform == "win32":
        pip = venv_path / "Scripts" / "pip.exe"
    
    requirements = ML_SERVICE_DIR / "requirements.txt"
    if requirements.exists():
        print("Installing ML service dependencies...")
        result = subprocess.run(
            [str(pip), "install", "-q", "-r", str(requirements)],
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            print(f"⚠️  Warning: ML service dependencies installation had issues")
            if result.stderr:
                # Show relevant error lines
                error_lines = [line for line in result.stderr.split('\n') if 'ERROR' in line or 'torch' in line.lower()]
                if error_lines:
                    print(f"   Error: {error_lines[0][:150]}")
            print(f"   Continuing anyway - dependencies might already be installed")
            # Don't fail - continue anyway


def start_backend():
    """Start the FastAPI backend server."""
    venv_python = BACKEND_DIR / "venv" / "bin" / "python"
    if sys.platform == "win32":
        venv_python = BACKEND_DIR / "venv" / "Scripts" / "python.exe"
    
    if not venv_python.exists():
        print("❌ Backend virtual environment not found. Run setup first.")
        sys.exit(1)
    
    print("🚀 Starting Backend (FastAPI) on http://localhost:8000")
    # Redirect output to log file for better debugging
    log_file = PROJECT_ROOT / "backend.log"
    log_handle = open(log_file, "w")
    process = subprocess.Popen(
        [
            str(venv_python),
            "-m", "uvicorn",
            "app.main:app",
            "--reload",
            "--host", "0.0.0.0",
            "--port", "8000"
        ],
        cwd=BACKEND_DIR,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
        text=True
    )
    processes.append(("Backend", process))
    print(f"   Backend logs: {log_file}")
    return process


def start_frontend():
    """Start the React frontend development server."""
    print("🚀 Starting Frontend (React) on http://localhost:5173")
    log_file = PROJECT_ROOT / "frontend.log"
    log_handle = open(log_file, "w")
    process = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=FRONTEND_DIR,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
        text=True
    )
    processes.append(("Frontend", process))
    print(f"   Frontend logs: {log_file}")
    return process


def start_ml_service():
    """Start the ML service."""
    venv_python = ML_SERVICE_DIR / "venv" / "bin" / "python"
    if sys.platform == "win32":
        venv_python = ML_SERVICE_DIR / "venv" / "Scripts" / "python.exe"
    
    if not venv_python.exists():
        print("❌ ML service virtual environment not found. Run setup first.")
        sys.exit(1)
    
    print("🚀 Starting ML Service (Flask) on http://localhost:5001")
    log_file = PROJECT_ROOT / "ml_service.log"
    log_handle = open(log_file, "w")
    process = subprocess.Popen(
        [str(venv_python), "app.py"],
        cwd=ML_SERVICE_DIR,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
        text=True
    )
    processes.append(("ML Service", process))
    print(f"   ML Service logs: {log_file}")
    return process


def print_output(name, process):
    """Print output from a process."""
    if process.stdout:
        for line in iter(process.stdout.readline, ''):
            if line:
                print(f"[{name}] {line.rstrip()}")


def cleanup():
    """Cleanup all processes on exit."""
    print("\n🛑 Shutting down services...")
    for name, process in processes:
        try:
            print(f"   Stopping {name}...")
            process.terminate()
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
        except Exception as e:
            print(f"   Error stopping {name}: {e}")
        finally:
            # Close log file handles
            if process.stdout and not process.stdout.closed:
                try:
                    process.stdout.close()
                except:
                    pass
    print("✓ All services stopped")


def signal_handler(sig, frame):
    """Handle interrupt signals."""
    cleanup()
    sys.exit(0)


def main():
    """Main function to run all services."""
    # Parse command line arguments
    auto_kill = '--auto-kill' in sys.argv or '-k' in sys.argv
    if auto_kill:
        # Set a flag to skip prompts
        os.environ['AUTO_KILL_PORTS'] = '1'
    
    print("=" * 60)
    print("Tor Traffic Correlation System - Startup")
    print("=" * 60)
    print()
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    print()
    
    # Setup services if needed
    setup_backend()
    setup_frontend()
    setup_ml_service()
    
    print()
    
    # Check and free ports before starting
    check_and_free_ports(auto_kill=auto_kill)
    
    print("=" * 60)
    print("Starting Services...")
    print("=" * 60)
    print()
    
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        # Start all services
        backend_process = start_backend()
        time.sleep(2)  # Give backend time to start
        
        frontend_process = start_frontend()
        time.sleep(1)
        
        ml_process = start_ml_service()
        time.sleep(2)  # Give ML service time to load model
        
        print()
        print("=" * 60)
        print("✅ All Services Started!")
        print("=" * 60)
        print()
        print("📍 Service URLs:")
        print("   • Frontend:  http://localhost:5173")
        print("   • Backend:   http://localhost:8000")
        print("   • API Docs:  http://localhost:8000/docs")
        print("   • ML Service: http://localhost:5001")
        print()
        print("📋 Log Files:")
        print("   • Backend:   backend.log")
        print("   • Frontend:  frontend.log")
        print("   • ML Service: ml_service.log")
        print()
        print("💡 Tip: Use 'tail -f <log_file>' to monitor service logs")
        print()
        print("Press Ctrl+C to stop all services")
        print("=" * 60)
        print()
        
        # Monitor processes
        while True:
            # Check if any process has died
            for name, process in processes:
                if process.poll() is not None:
                    print(f"⚠️  {name} has stopped unexpectedly (exit code: {process.returncode})")
                    # Read last few lines from log file
                    log_file = PROJECT_ROOT / f"{name.lower().replace(' ', '_')}.log"
                    if log_file.exists():
                        try:
                            with open(log_file, "r") as f:
                                lines = f.readlines()
                                if lines:
                                    print(f"   Last log lines:")
                                    for line in lines[-5:]:  # Show last 5 lines
                                        print(f"     {line.rstrip()}")
                        except Exception:
                            pass
            
            time.sleep(1)
            
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"❌ Error: {e}")
        cleanup()
        sys.exit(1)
    finally:
        cleanup()


if __name__ == "__main__":
    main()

