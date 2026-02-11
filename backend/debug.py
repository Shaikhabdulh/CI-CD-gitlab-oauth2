"""
Debug Dashboard Module for GitLab OAuth
Serves the debug dashboard HTML template
"""

from fastapi import Request
from fastapi.templating import Jinja2Templates
from pathlib import Path

# Get the directory where this script is located
BASE_DIR = Path(__file__).resolve().parent

# Initialize Jinja2 templates with absolute path
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

async def debug_dashboard(request: Request):
    """
    Serve the debug dashboard
    """
    return templates.TemplateResponse("debug_dashboard.html", {"request": request})
