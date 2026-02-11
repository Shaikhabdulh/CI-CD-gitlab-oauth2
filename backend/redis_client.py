"""
Redis client for session management
"""
import redis
import json
from typing import Dict, List, Optional
from config import settings
import time


class RedisSessionManager:
    """Manage OAuth sessions in Redis"""
    
    def __init__(self):
        self.redis_client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
            decode_responses=True
        )
        self.session_prefix = "oauth_session:"
        self.oauth_state_prefix = "oauth_state:"
    
    def ping(self) -> bool:
        """Check Redis connection"""
        try:
            return self.redis_client.ping()
        except Exception as e:
            print(f"❌ Redis connection failed: {e}")
            return False
    
    # ==================== SESSION MANAGEMENT ====================
    
    def create_session(self, session_id: str, session_data: Dict, ttl: int = None) -> bool:
        """Create a new session"""
        try:
            key = f"{self.session_prefix}{session_id}"
            # Add metadata
            session_data['session_id'] = session_id
            session_data['stored_at'] = int(time.time())
            
            self.redis_client.set(key, json.dumps(session_data))
            
            # Set expiry if provided
            if ttl:
                self.redis_client.expire(key, ttl)
            
            return True
        except Exception as e:
            print(f"❌ Failed to create session: {e}")
            return False
    
    def get_session(self, session_id: str) -> Optional[Dict]:
        """Get session by ID"""
        try:
            key = f"{self.session_prefix}{session_id}"
            data = self.redis_client.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            print(f"❌ Failed to get session: {e}")
            return None
    
    def delete_session(self, session_id: str) -> bool:
        """Delete a session"""
        try:
            key = f"{self.session_prefix}{session_id}"
            return self.redis_client.delete(key) > 0
        except Exception as e:
            print(f"❌ Failed to delete session: {e}")
            return False
    
    def get_all_sessions(self) -> List[Dict]:
        """Get all active sessions"""
        try:
            pattern = f"{self.session_prefix}*"
            keys = self.redis_client.keys(pattern)
            
            sessions = []
            for key in keys:
                data = self.redis_client.get(key)
                if data:
                    sessions.append(json.loads(data))
            
            return sessions
        except Exception as e:
            print(f"❌ Failed to get all sessions: {e}")
            return []
    
    def cleanup_expired_sessions(self) -> int:
        """Remove expired sessions (Redis handles this automatically with TTL)"""
        # Redis automatically removes expired keys, but we can manually check
        try:
            current_time = int(time.time())
            expired_count = 0
            
            for session in self.get_all_sessions():
                if session.get('expires_at', 0) < current_time:
                    self.delete_session(session['session_id'])
                    expired_count += 1
            
            return expired_count
        except Exception as e:
            print(f"❌ Cleanup failed: {e}")
            return 0
    
    # ==================== OAUTH STATE MANAGEMENT ====================
    
    def store_oauth_state(self, state: str, data: Dict, ttl: int = 600) -> bool:
        """Store OAuth state (expires in 10 minutes by default)"""
        try:
            key = f"{self.oauth_state_prefix}{state}"
            self.redis_client.setex(key, ttl, json.dumps(data))
            return True
        except Exception as e:
            print(f"❌ Failed to store OAuth state: {e}")
            return False
    
    def get_oauth_state(self, state: str) -> Optional[Dict]:
        """Get OAuth state"""
        try:
            key = f"{self.oauth_state_prefix}{state}"
            data = self.redis_client.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            print(f"❌ Failed to get OAuth state: {e}")
            return None
    
    def delete_oauth_state(self, state: str) -> bool:
        """Delete OAuth state"""
        try:
            key = f"{self.oauth_state_prefix}{state}"
            return self.redis_client.delete(key) > 0
        except Exception as e:
            print(f"❌ Failed to delete OAuth state: {e}")
            return False
    
    # ==================== STATS ====================
    
    def get_session_count(self) -> int:
        """Get total session count"""
        try:
            pattern = f"{self.session_prefix}*"
            return len(self.redis_client.keys(pattern))
        except Exception as e:
            print(f"❌ Failed to get session count: {e}")
            return 0
    
    def clear_all_sessions(self) -> int:
        """Clear all sessions (for testing)"""
        try:
            pattern = f"{self.session_prefix}*"
            keys = self.redis_client.keys(pattern)
            if keys:
                return self.redis_client.delete(*keys)
            return 0
        except Exception as e:
            print(f"❌ Failed to clear sessions: {e}")
            return 0


# Global Redis session manager instance
redis_manager = RedisSessionManager()
