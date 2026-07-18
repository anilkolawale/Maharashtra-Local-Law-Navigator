import subprocess
import sys
import os
import time

def run():
    print("[Orchestrator] Starting Decoupled Maharashtra Local Law Navigator...")

    # Resolve project root dir
    root_dir = os.path.dirname(os.path.abspath(__file__))

    # 1. Start FastAPI backend (port 8000)
    backend_path = os.path.join(root_dir, "RAG", "backend", "main.py")
    backend_cwd = os.path.join(root_dir, "RAG", "backend")
    print(f"[Orchestrator] Launching FastAPI Backend on port 8000...")
    backend_proc = subprocess.Popen(
        [sys.executable, backend_path],
        cwd=backend_cwd
    )

    # 2. Start Frontend Web Server (port 8080)
    frontend_dir = os.path.join(root_dir, "RAG", "frontend")
    print(f"[Orchestrator] Launching Static Web Frontend on port 8080...")
    frontend_proc = subprocess.Popen(
        [sys.executable, "-m", "http.server", "8080"],
        cwd=frontend_dir
    )

    print("\n[Orchestrator] Both servers started successfully!")
    print("  -> Backend API   : http://127.0.0.1:8000")
    print("  -> HTML5 Frontend: http://127.0.0.1:8080")
    print("Press Ctrl+C to terminate both servers.")

    try:
        while True:
            # Check if processes are still alive
            if backend_proc.poll() is not None:
                print("[Orchestrator] Error: Backend process exited unexpectedly.")
                break
            if frontend_proc.poll() is not None:
                print("[Orchestrator] Error: Frontend process exited unexpectedly.")
                break
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[Orchestrator] Terminating both servers...")
    finally:
        # Clean termination of both processes
        backend_proc.terminate()
        frontend_proc.terminate()
        backend_proc.wait()
        frontend_proc.wait()
        print("[Orchestrator] Both processes terminated cleanly. Exit.")

if __name__ == "__main__":
    run()
