"""
Configuration management for Twitch Shorts Factory
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from dataclasses import dataclass
from typing import List

# Load environment variables
load_dotenv()


@dataclass
class TwitchConfig:
    """Twitch API configuration"""
    client_id: str
    client_secret: str
    
    @classmethod
    def from_env(cls) -> "TwitchConfig":
        return cls(
            client_id=os.getenv("TWITCH_CLIENT_ID", ""),
            client_secret=os.getenv("TWITCH_CLIENT_SECRET", "")
        )


@dataclass
class GeminiConfig:
    """Gemini AI configuration"""
    api_key: str
    model: str = "gemini-2.5-flash"
    
    @classmethod
    def from_env(cls) -> "GeminiConfig":
        return cls(
            api_key=os.getenv("GEMINI_API_KEY", "")
        )


@dataclass
class PathConfig:
    """File path configuration"""
    base_dir: Path
    raw_clips: Path
    shorts: Path
    thumbnails: Path
    database: Path
    logs: Path
    
    # Alias for compatibility
    @property
    def processed_clips(self) -> Path:
        """Alias for shorts - for backwards compatibility"""
        return self.shorts
    
    @classmethod
    def from_env(cls, base_dir: Path = None) -> "PathConfig":
        if base_dir is None:
            base_dir = Path(__file__).parent.parent
        
        config = cls(
            base_dir=base_dir,
            raw_clips=base_dir / os.getenv("CLIPS_RAW_DIR", "clips/raw"),
            shorts=base_dir / os.getenv("CLIPS_SHORTS_DIR", "clips/shorts"),
            thumbnails=base_dir / os.getenv("CLIPS_THUMBNAILS_DIR", "clips/thumbnails"),
            database=base_dir / os.getenv("DATABASE_FILE", "database/clips_database.json"),
            logs=base_dir / os.getenv("LOG_FILE", "logs/factory.log")
        )
        
        # Ensure directories exist
        config.raw_clips.mkdir(parents=True, exist_ok=True)
        config.shorts.mkdir(parents=True, exist_ok=True)
        config.thumbnails.mkdir(parents=True, exist_ok=True)
        config.database.parent.mkdir(parents=True, exist_ok=True)
        config.logs.parent.mkdir(parents=True, exist_ok=True)
        
        return config


@dataclass
class ProcessingConfig:
    """Video processing configuration"""
    max_duration: int
    min_duration: int
    scan_interval: int
    max_clips_per_run: int
    retry_attempts: int
    default_game_ids: List[str]
    
    @classmethod
    def from_env(cls) -> "ProcessingConfig":
        game_ids_str = os.getenv("DEFAULT_GAME_IDS", "509658,32982,21779,33214")
        return cls(
            max_duration=int(os.getenv("MAX_CLIP_DURATION", "60")),
            min_duration=int(os.getenv("MIN_CLIP_DURATION", "15")),
            scan_interval=int(os.getenv("SCAN_INTERVAL_MINUTES", "30")),
            max_clips_per_run=int(os.getenv("MAX_CLIPS_PER_RUN", "10")),
            retry_attempts=int(os.getenv("RETRY_ATTEMPTS", "3")),
            default_game_ids=[gid.strip() for gid in game_ids_str.split(",")]
        )


class Config:
    """Main configuration container"""
    
    def __init__(self, base_dir: Path = None):
        self.twitch = TwitchConfig.from_env()
        self.gemini = GeminiConfig.from_env()
        self.paths = PathConfig.from_env(base_dir)
        self.processing = ProcessingConfig.from_env()
    
    def validate(self) -> List[str]:
        """Validate configuration and return list of errors"""
        errors = []
        
        if not self.twitch.client_id:
            errors.append("TWITCH_CLIENT_ID is not set")
        if not self.twitch.client_secret:
            errors.append("TWITCH_CLIENT_SECRET is not set")
        if not self.gemini.api_key:
            errors.append("GEMINI_API_KEY is not set")
        
        return errors


# Global config instance
config = Config()
