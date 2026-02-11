from pydantic_settings import BaseSettings
from functools import lru_cache
from pathlib import Path

env_path = Path(__file__).parent.parent / '.env'


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # GitLab Configuration
    GITLAB_URL: str = ""
    GITLAB_CLIENT_ID: str
    GITLAB_CLIENT_SECRET: str
    GITLAB_REDIRECT_URI: str
    
    # Port configurations
    BACKEND_PORT: int = 5050
    FRONTEND_PORT: int = 3000
    
    # Redis Configuration
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str = ""
    
    # Debug mode
    DEBUG_MODE: bool = True
    
    # Dashboard settings
    DASHBOARD_REFRESH_INTERVAL: int = 3  # Refresh interval in seconds

    #Backend URL
    BACKEND_URL: str =""

    @property
    def FRONTEND_URL(self) -> str:
        """Dynamic frontend URL based on port"""
        return f"{self.BACKEND_URL}:{self.FRONTEND_PORT}"
    
    @property
    def REDIS_URL(self) -> str:
        """Redis connection URL"""
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
    
    class Config:
        env_file = str(env_path)
        env_file_encoding = 'utf-8'
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


settings = get_settings()
