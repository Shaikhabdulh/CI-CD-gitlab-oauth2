import subprocess
import sys
from pathlib import Path


def install_dependencies():
    """Install frontend and backend dependencies using uv"""
    project_root = Path(__file__).parent
    frontend_req = project_root / "frontend" / "requirements.txt"
    backend_req = project_root / "backend" / "requirements.txt"
    
    print("📦 Installing dependencies...\n")
    
    # Install frontend dependencies
    print("🎨 Installing frontend dependencies...")
    try:
        result = subprocess.run(
            ["uv", "pip", "install", "-r", str(frontend_req)],
            capture_output=True,
            text=True,
            check=True
        )
        print(result.stdout)
        print("✅ Frontend dependencies installed\n")
    except subprocess.CalledProcessError as e:
        print(f"❌ Frontend installation failed:\n{e.stderr}")
        sys.exit(1)
    
    # Install backend dependencies
    print("⚙️  Installing backend dependencies...")
    try:
        result = subprocess.run(
            ["uv", "pip", "install", "-r", str(backend_req)],
            capture_output=True,
            text=True,
            check=True
        )
        print(result.stdout)
        print("✅ Backend dependencies installed\n")
    except subprocess.CalledProcessError as e:
        print(f"❌ Backend installation failed:\n{e.stderr}")
        sys.exit(1)


def main():
    print("🚀 Starting oauth2-gitlab application...\n")
    
    # Install dependencies first
    install_dependencies()
    
    project_root = Path(__file__).parent
    backend_script = project_root / "backend" / "main.py"
    frontend_script = project_root / "frontend" / "app.py"
    
    try:
        # Start both processes
        backend = subprocess.Popen([sys.executable, str(backend_script)])
        frontend = subprocess.Popen([sys.executable, str(frontend_script)])
        
        print(f"✅ Backend started (PID: {backend.pid})")
        print(f"✅ Frontend started (PID: {frontend.pid})")
        print("\nPress Ctrl+C to stop both services\n")
        
        # Wait for both
        backend.wait()
        frontend.wait()
        
    except KeyboardInterrupt:
        print("\n⏹️  Stopping services...")
        backend.terminate()
        frontend.terminate()
        backend.wait()
        frontend.wait()
        print("✅ Stopped")


if __name__ == "__main__":
    main()
