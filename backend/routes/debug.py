"""
Debug and Admin Dashboard API Routes
"""

from fastapi import APIRouter, Request, HTTPException
from config import settings
from redis_client import redis_manager
from utils import get_device_icon, get_os_icon, get_browser_icon
from datetime import datetime
import time

router = APIRouter(prefix="/api/debug", tags=["Debug"])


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


def calculate_time_remaining(session_data):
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


@router.get("/config")
async def get_dashboard_config():
    """Get dashboard configuration settings"""
    return {
        "refresh_interval": settings.DASHBOARD_REFRESH_INTERVAL,
        "timestamp": datetime.now().isoformat()
    }


@router.get("/stats")
async def get_dashboard_stats():
    """Get dashboard statistics"""
    from main import auth_logs, app_start_time
    
    redis_manager.cleanup_expired_sessions()
    
    sessions = redis_manager.get_all_sessions()
    current_time = int(time.time())
    
    active = sum(1 for s in sessions if s.get('expires_at', 0) >= current_time)
    
    active_sessions_data = [s for s in sessions if s.get('expires_at', 0) >= current_time]
    if active_sessions_data:
        avg_lifetime = sum(s.get('expires_in', 0) for s in active_sessions_data) // len(active_sessions_data)
        token_lifetime_display = format_seconds(avg_lifetime)
    else:
        token_lifetime_display = "No sessions"
    
    # Calculate uptime
    uptime_seconds = int(time.time() - app_start_time)
    if uptime_seconds < 60:
        uptime = f"{uptime_seconds}s"
    elif uptime_seconds < 3600:
        uptime = f"{uptime_seconds // 60}m"
    else:
        hours = uptime_seconds // 3600
        minutes = (uptime_seconds % 3600) // 60
        if minutes > 0:
            uptime = f"{hours}h {minutes}m"
        else:
            uptime = f"{hours}h"
    
    return {
        "total_sessions": len(sessions),
        "active_sessions": active,
        "total_events": len(auth_logs),
        "uptime": uptime,
        "redis_connected": redis_manager.ping()
    }


@router.get("/active-sessions")
async def debug_active_sessions():
    """Show all active sessions with full details"""
    redis_manager.cleanup_expired_sessions()
    
    sessions = redis_manager.get_all_sessions()
    current_time = int(time.time())
    
    session_list = []
    for data in sessions:
        expires_at = data.get('expires_at', 0)
        time_remaining, progress = calculate_time_remaining(data)
        is_expired = expires_at < current_time
        token_lifetime = format_seconds(data.get('expires_in', 0))
        
        user_agent = data.get('user_agent', {})
        device_icon = get_device_icon(user_agent)
        os_icon = get_os_icon(user_agent.get('os_family', ''))
        browser_icon = get_browser_icon(user_agent.get('browser_family', ''))
        
        session_list.append({
            "session_id": data['session_id'],
            "session_id_short": data['session_id'][:15] + "...",
            "created_at": datetime.fromtimestamp(data.get('created_at', 0)).strftime('%H:%M:%S'),
            "expires_at": datetime.fromtimestamp(expires_at).strftime('%H:%M:%S'),
            "time_remaining": time_remaining,
            "progress_percentage": progress,
            "is_expired": is_expired,
            "token_lifetime": token_lifetime,
            "ip_address": data.get('ip_address', 'Unknown'),
            "user_agent": user_agent,
            "device_icon": device_icon,
            "os_icon": os_icon,
            "browser_icon": browser_icon,
            "location": data.get('location', 'Unknown')
        })
    
    session_list.sort(key=lambda x: x['expires_at'], reverse=True)
    
    return {"sessions": session_list}


@router.get("/auth-logs")
async def debug_auth_logs(limit: int = 30):
    """Get recent OAuth flow events"""
    from main import auth_logs
    
    return {
        "total_events": len(auth_logs),
        "events": list(auth_logs)[-limit:][::-1]
    }


@router.delete("/clear-logs")
async def clear_auth_logs():
    """Clear all auth logs"""
    from main import auth_logs, log_auth_event
    
    auth_logs.clear()
    log_auth_event("SYSTEM", "Auth logs cleared", "🗑️")
    return {"message": "Logs cleared successfully"}
