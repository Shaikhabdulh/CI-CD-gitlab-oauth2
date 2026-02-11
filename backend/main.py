from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, HTMLResponse
from contextlib import asynccontextmanager
import httpx
import secrets
import hashlib
import base64
from typing import Dict, Tuple
from pydantic import BaseModel
import uvicorn
from config import settings
import time
from datetime import datetime
from collections import deque
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path


from debug import debug_dashboard  # Template renderer
from routes import debug as debug_routes  # API router

from redis_client import redis_manager
from utils import parse_user_agent, get_device_icon

# ==================== MODELS ====================

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "Bearer"


class SessionInfo(BaseModel):
    session_id: str
    created_at: str
    expires_at: str
    time_remaining: str
    is_expired: bool
    progress_percentage: int
    token_lifetime: str
    ip_address: str
    user_agent: Dict
    location: str


class AuthEvent(BaseModel):
    timestamp: str
    event: str
    details: str
    icon: str


class DashboardStats(BaseModel):
    total_sessions: int
    active_sessions: int
    expired_sessions: int
    total_events: int
    token_lifetime: str
    uptime: str
    redis_connected: bool


# ==================== STORAGE ====================

auth_logs: deque = deque(maxlen=100)
app_start_time = time.time()


# ==================== HELPER FUNCTIONS ====================

def format_seconds(seconds: int) -> str:
    """Format seconds into human-readable time"""
    if seconds < 60:
        return f"{seconds}s"
    elif seconds < 3600:
        minutes = seconds // 60
        return f"{minutes}m"
    else:
        hours = seconds / 3600
        if hours == int(hours):
            return f"{int(hours)}h"
        else:
            hours_int = int(hours)
            minutes = (seconds % 3600) // 60
            if minutes > 0:
                return f"{hours_int}h {minutes}m"
            else:
                return f"{hours_int}h"


def log_auth_event(event_type: str, details: str, icon: str = "🔐"):
    """Log OAuth flow events"""
    auth_logs.append({
        "timestamp": datetime.now().strftime('%H:%M:%S'),
        "full_timestamp": datetime.now().isoformat(),
        "event": event_type,
        "details": details,
        "icon": icon
    })


def calculate_time_remaining(session_data: Dict) -> Tuple[str, int]:
    """Calculate time remaining and progress percentage"""
    current_time = int(time.time())
    expires_at = session_data.get('expires_at', 0)
    created_at = session_data.get('created_at', 0)
    
    remaining = expires_at - current_time
    total_time = expires_at - created_at
    
    if remaining <= 0:
        return "Expired", 100
    
    if total_time <= 0:
        return "Unknown", 0
    
    hours = remaining // 3600
    minutes = (remaining % 3600) // 60
    seconds = remaining % 60
    
    progress = int(((total_time - remaining) / total_time) * 100)
    
    if hours > 0:
        time_str = f"{hours}h {minutes}m"
    elif minutes > 0:
        time_str = f"{minutes}m {seconds}s"
    else:
        time_str = f"{seconds}s"
    
    return time_str, progress


def cleanup_expired_sessions():
    """Remove expired sessions"""
    return redis_manager.cleanup_expired_sessions()


def generate_pkce_pair() -> Tuple[str, str]:
    """Generate PKCE code verifier and challenge"""
    code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('utf-8')
    code_verifier = code_verifier.replace('=', '').replace('+', '-').replace('/', '_')
    
    code_challenge = hashlib.sha256(code_verifier.encode('utf-8')).digest()
    code_challenge = base64.urlsafe_b64encode(code_challenge).decode('utf-8')
    code_challenge = code_challenge.replace('=', '').replace('+', '-').replace('/', '_')
    
    return code_verifier, code_challenge


def get_app_uptime() -> str:
    """Calculate application uptime"""
    uptime_seconds = int(time.time() - app_start_time)
    hours = uptime_seconds // 3600
    minutes = (uptime_seconds % 3600) // 60
    
    if hours > 0:
        return f"{hours}h {minutes}m"
    else:
        return f"{minutes}m"


def get_client_ip(request: Request) -> str:
    """Extract client IP address from request"""
    # Check for forwarded IP (if behind proxy)
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip
    
    # Fallback to direct client
    if request.client:
        return request.client.host
    
    return "Unknown"


async def verify_session(session_id: str) -> Dict:
    """Verify session exists and not expired"""
    session_data = redis_manager.get_session(session_id)
    
    if not session_data:
        raise HTTPException(status_code=401, detail="Invalid session")
    
    if session_data['expires_at'] < int(time.time()):
        redis_manager.delete_session(session_id)
        raise HTTPException(status_code=401, detail="Session expired - please login again")
    
    return session_data


# ==================== LIFESPAN CONTEXT MANAGER ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler"""
    # Startup
    log_auth_event("SYSTEM", "Backend server started", "🚀")
    print("=" * 80)
    print("🚀 GitLab OAuth Backend Started!")
    print(f"📊 Debug Dashboard: {settings.BACKEND_URL}:{settings.BACKEND_PORT}/debug")
    print(f"📚 API Docs: {settings.BACKEND_URL}:{settings.BACKEND_PORT}/docs")
    print(f"🔧 Debug Mode: {settings.DEBUG_MODE}")
    print(f"🔑 GitLab URL: {settings.GITLAB_URL}")
    
    # Test Redis connection
    if redis_manager.ping():
        print(f"✅ Redis Connected: {settings.REDIS_HOST}:{settings.REDIS_PORT}")
    else:
        print(f"❌ Redis Connection Failed!")
    
    print("=" * 80)
    
    yield
    
    # Shutdown
    log_auth_event("SYSTEM", "Backend server shutting down", "🛑")
    session_count = redis_manager.get_session_count()
    print("=" * 80)
    print("🛑 GitLab OAuth Backend Shutting Down...")
    print(f"📊 Final Stats: {session_count} sessions, {len(auth_logs)} events logged")
    print("=" * 80)


# ==================== APP INITIALIZATION ====================

app = FastAPI(
    title="GitLab OAuth Manager",
    description="Secure OAuth 2.0 with PKCE for GitLab integration",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)


# Include debug API routes
app.include_router(debug_routes.router)

# Get the directory where this script is located
BASE_DIR = Path(__file__).resolve().parent

# Mount static files
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

# Initialize templates
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.FRONTEND_URL,                          # http://systemip:3000
        f"http://localhost:{settings.FRONTEND_PORT}",   # http://localhost:3000
        f"http://127.0.0.1:{settings.FRONTEND_PORT}",  # http://127.0.0.1:3000
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== MAIN ENDPOINTS ====================

@app.get("/", response_model=Dict)
async def root():
    """API information endpoint"""
    cleanup_expired_sessions()
    
    sessions = redis_manager.get_all_sessions()
    current_time = int(time.time())
    active_sessions = [s for s in sessions if s.get('expires_at', 0) >= current_time]
    
    if active_sessions:
        avg_lifetime = sum(s.get('expires_in', 0) for s in active_sessions) // len(active_sessions)
        token_expiry_display = format_seconds(avg_lifetime)
    else:
        token_expiry_display = "No active sessions"
    
    return {
        "app": "GitLab OAuth Manager",
        "version": "2.0.0",
        "status": "running",
        "uptime": get_app_uptime(),
        "config": {
            "gitlab_url": settings.GITLAB_URL,
            "redirect_uri": settings.GITLAB_REDIRECT_URI,
            "token_expiry": token_expiry_display,
            "debug_mode": settings.DEBUG_MODE,
            "redis_connected": redis_manager.ping()
        },
        "endpoints": {
            "debug_dashboard": f"{settings.BACKEND_URL}:{settings.BACKEND_PORT}/debug",
            "swagger_docs": f"{settings.BACKEND_URL}:{settings.BACKEND_PORT}/docs",
            "frontend": settings.FRONTEND_URL
        },
        "stats": {
            "active_sessions": len(sessions),
            "total_events": len(auth_logs)
        }
    }


@app.get("/api/auth/login")
async def login(request: Request):
    """Initiate OAuth flow"""
    cleanup_expired_sessions()
    
    state = secrets.token_urlsafe(32)
    code_verifier, code_challenge = generate_pkce_pair()
    
    # Store in Redis with 10 minute expiry
    redis_manager.store_oauth_state(state, {
        'code_verifier': code_verifier,
        'timestamp': int(time.time()),
        'ip_address': get_client_ip(request)
    }, ttl=600)
    
    log_auth_event("LOGIN_INITIATED", f"State: {state[:10]}... from {get_client_ip(request)}", "🚀")
    
    auth_params = {
        'client_id': settings.GITLAB_CLIENT_ID,
        'redirect_uri': settings.GITLAB_REDIRECT_URI,
        'response_type': 'code',
        'state': state,
        'scope': 'api',
        'code_challenge': code_challenge,
        'code_challenge_method': 'S256'
    }
    
    auth_url = f"{settings.GITLAB_URL}/oauth/authorize"
    query_string = "&".join([f"{k}={v}" for k, v in auth_params.items()])
    
    log_auth_event("REDIRECT", "User → GitLab authorization page", "🔄")
    
    return {
        "auth_url": f"{auth_url}?{query_string}",
        "state": state
    }


@app.get("/api/auth/callback")
async def callback(code: str, state: str, request: Request):
    """Handle OAuth callback"""
    log_auth_event("CALLBACK", "Authorization code received", "📥")
    
    # Verify state from Redis
    oauth_state_data = redis_manager.get_oauth_state(state)
    if not oauth_state_data:
        log_auth_event("ERROR", "Invalid state parameter", "❌")
        raise HTTPException(status_code=400, detail="Invalid state parameter")
    
    log_auth_event("VERIFIED", "State validated (CSRF protection)", "✅")
    
    code_verifier = oauth_state_data['code_verifier']
    redis_manager.delete_oauth_state(state)
    
    # Extract client info
    client_ip = get_client_ip(request)
    user_agent_string = request.headers.get("User-Agent", "")
    user_agent_data = parse_user_agent(user_agent_string)
    
    # Exchange code for token
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            log_auth_event("EXCHANGE", "Requesting access token...", "🔄")
            
            response = await client.post(
                f"{settings.GITLAB_URL}/oauth/token",
                data={
                    'client_id': settings.GITLAB_CLIENT_ID,
                    'client_secret': settings.GITLAB_CLIENT_SECRET,
                    'code': code,
                    'grant_type': 'authorization_code',
                    'redirect_uri': settings.GITLAB_REDIRECT_URI,
                    'code_verifier': code_verifier
                },
                headers={'Content-Type': 'application/x-www-form-urlencoded'}
            )
            
            if response.status_code != 200:
                log_auth_event("ERROR", f"Token exchange failed: {response.status_code}", "❌")
                raise HTTPException(status_code=400, detail=f"Token exchange failed: {response.text}")
            
            token_data = response.json()
            current_time = int(time.time())
            
            gitlab_expires_in = token_data['expires_in']
            expires_at = current_time + gitlab_expires_in
            
            # Create session in Redis
            session_id = secrets.token_urlsafe(32)
            session_data = {
                'access_token': token_data['access_token'],
                'refresh_token': token_data['refresh_token'],
                'expires_in': gitlab_expires_in,
                'created_at': current_time,
                'expires_at': expires_at,
                'token_issued_at': datetime.fromtimestamp(current_time).isoformat(),
                'ip_address': client_ip,
                'user_agent': user_agent_data,
                'location': f"{user_agent_data['os']} - {user_agent_data['browser']}"
            }
            
            # Store in Redis with TTL
            redis_manager.create_session(session_id, session_data, ttl=gitlab_expires_in)
            
            expiry_time = datetime.fromtimestamp(expires_at).strftime('%H:%M:%S')
            expiry_display = format_seconds(gitlab_expires_in)
            
            device_icon = get_device_icon(user_agent_data)
            
            print("=" * 80)
            print("📦 TOKEN & SESSION CREATED:")
            print(f"   Expires in: {gitlab_expires_in}s ({expiry_display})")
            print(f"   Expires at: {expiry_time}")
            print(f"   Session ID: {session_id[:20]}...")
            print(f"   {device_icon} IP: {client_ip}")
            print(f"   🌐 Browser: {user_agent_data['browser']}")
            print(f"   💻 OS: {user_agent_data['os']}")
            print("=" * 80)
            
            log_auth_event("SUCCESS", f"{device_icon} Token from {client_ip} ({user_agent_data['os']})", "🎉")
            log_auth_event("SESSION", f"Created: {session_id[:10]}...", "💾")
            
            return RedirectResponse(
                url=f"{settings.FRONTEND_URL}/dashboard?session_id={session_id}"
            )
            
        except httpx.HTTPError as e:
            log_auth_event("ERROR", f"HTTP error: {str(e)}", "❌")
            raise HTTPException(status_code=500, detail=f"HTTP error: {str(e)}")


@app.get("/api/projects")
async def get_projects(session_id: str, page: int = 1, per_page: int = 20):
    """Get GitLab projects"""
    session_data = await verify_session(session_id)
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(
                f"{settings.GITLAB_URL}/api/v4/projects",
                headers={'Authorization': f'Bearer {session_data["access_token"]}'},
                params={'page': page, 'per_page': per_page, 'owned': True, 'simple': True}
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail="Failed to fetch projects")
            
            return response.json()
            
        except httpx.HTTPError as e:
            raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/user")
async def get_user(session_id: str):
    """Get current user info"""
    session_data = await verify_session(session_id)
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(
                f"{settings.GITLAB_URL}/api/v4/user",
                headers={'Authorization': f'Bearer {session_data["access_token"]}'}
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail="Failed to fetch user")
            
            return response.json()
            
        except httpx.HTTPError as e:
            raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/auth/logout")
async def logout(session_id: str):
    """Logout and revoke token"""
    session_data = redis_manager.get_session(session_id)
    
    if session_data:
        access_token = session_data['access_token']
        
        log_auth_event("LOGOUT", f"Session: {session_id[:10]}...", "🚪")
        
        async with httpx.AsyncClient(timeout=5.0) as client:
            try:
                await client.post(
                    f"{settings.GITLAB_URL}/oauth/revoke",
                    data={
                        'client_id': settings.GITLAB_CLIENT_ID,
                        'client_secret': settings.GITLAB_CLIENT_SECRET,
                        'token': access_token
                    },
                    headers={'Content-Type': 'application/x-www-form-urlencoded'}
                )
                log_auth_event("REVOKED", "Token invalidated on GitLab", "✅")
            except Exception as e:
                log_auth_event("WARNING", f"Token revocation failed: {str(e)}", "⚠️")
        
        redis_manager.delete_session(session_id)
        log_auth_event("DELETED", "Session removed from Redis", "🗑️")
    
    return {"message": "Logged out successfully"}


@app.delete("/api/admin/sessions/{session_id}")
async def revoke_session(session_id: str):
    """Revoke a specific session (admin endpoint)"""
    session_data = redis_manager.get_session(session_id)
    
    if not session_data:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Revoke token on GitLab
    async with httpx.AsyncClient(timeout=5.0) as client:
        try:
            await client.post(
                f"{settings.GITLAB_URL}/oauth/revoke",
                data={
                    'client_id': settings.GITLAB_CLIENT_ID,
                    'client_secret': settings.GITLAB_CLIENT_SECRET,
                    'token': session_data['access_token']
                },
                headers={'Content-Type': 'application/x-www-form-urlencoded'}
            )
        except Exception as e:
            print(f"⚠️ Token revocation failed: {e}")
    
    # Delete from Redis
    redis_manager.delete_session(session_id)
    
    ip = session_data.get('ip_address', 'Unknown')
    log_auth_event("ADMIN_REVOKE", f"Session revoked: {session_id[:10]}... from {ip}", "🔨")
    
    return {"message": "Session revoked successfully", "session_id": session_id}


@app.get("/api/projects/{project_id}")
async def get_project(project_id: int, session_id: str):
    """Get specific project details"""
    session_data = await verify_session(session_id)
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(
                f"{settings.GITLAB_URL}/api/v4/projects/{project_id}",
                headers={'Authorization': f'Bearer {session_data["access_token"]}'}
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail="Failed to fetch project")
            
            return response.json()
            
        except httpx.HTTPError as e:
            raise HTTPException(status_code=500, detail=str(e))


# ==================== DEBUG ENDPOINTS ====================
@app.get("/debug", response_class=HTMLResponse)
async def debug_dashboard_route(request: Request):
    """Serve the debug dashboard"""
    return await debug_dashboard(request)

# ==================== MAIN ENTRY POINT ====================

if __name__ == "__main__":
    uvicorn.run(
        "main:app", 
        host="0.0.0.0", 
        port=settings.BACKEND_PORT, 
        reload=True,
        log_level="info"
    )
