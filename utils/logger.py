"""
Logging configuration for Twitch Shorts Factory
"""

import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional


class ColoredFormatter(logging.Formatter):
    """Custom formatter with colors for console output"""
    
    COLORS = {
        'DEBUG': '\033[36m',     # Cyan
        'INFO': '\033[32m',      # Green
        'WARNING': '\033[33m',   # Yellow
        'ERROR': '\033[31m',     # Red
        'CRITICAL': '\033[35m',  # Magenta
        'RESET': '\033[0m'
    }
    
    def format(self, record):
        color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        reset = self.COLORS['RESET']
        
        # Add color to levelname
        record.levelname = f"{color}{record.levelname}{reset}"
        return super().format(record)


def setup_logger(
    name: str = "twitch_shorts",
    log_file: Optional[Path] = None,
    level: int = logging.INFO
) -> logging.Logger:
    """
    Setup and return a configured logger
    
    Args:
        name: Logger name
        log_file: Optional path to log file
        level: Logging level
        
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Prevent duplicate handlers
    if logger.handlers:
        return logger
    
    # Console handler with colors
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_format = ColoredFormatter(
        '%(asctime)s │ %(levelname)s │ %(message)s',
        datefmt='%H:%M:%S'
    )
    console_handler.setFormatter(console_format)
    logger.addHandler(console_handler)
    
    # File handler (no colors)
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(level)
        file_format = logging.Formatter(
            '%(asctime)s │ %(levelname)s │ %(name)s │ %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_format)
        logger.addHandler(file_handler)
    
    return logger


class FactoryLogger:
    """
    Specialized logger for the Shorts Factory with structured logging methods
    """
    
    def __init__(self, log_file: Optional[Path] = None):
        self.logger = setup_logger("twitch_shorts", log_file)
        self.stats = {
            "clips_discovered": 0,
            "clips_downloaded": 0,
            "clips_processed": 0,
            "clips_failed": 0,
            "ai_analyses": 0,
            "errors": 0
        }
    
    def clip_discovered(self, clip_id: str, streamer: str, views: int):
        """Log clip discovery"""
        self.stats["clips_discovered"] += 1
        self.logger.info(f"📡 Discovered clip {clip_id} from {streamer} ({views:,} views)")
    
    def clip_downloading(self, clip_id: str, url: str):
        """Log clip download start"""
        self.logger.info(f"⬇️  Downloading clip {clip_id}...")
    
    def clip_downloaded(self, clip_id: str, file_path: Path, size_mb: float):
        """Log successful clip download"""
        self.stats["clips_downloaded"] += 1
        self.logger.info(f"✅ Downloaded {clip_id} ({size_mb:.1f} MB)")
    
    def clip_processing(self, clip_id: str):
        """Log clip processing start"""
        self.logger.info(f"🎬 Processing clip {clip_id}...")
    
    def clip_processed(self, clip_id: str, output_path: Path, duration: float):
        """Log successful clip processing"""
        self.stats["clips_processed"] += 1
        self.logger.info(f"🎥 Created Short from {clip_id} ({duration:.1f}s)")
    
    def ai_analysis_start(self, clip_id: str):
        """Log AI analysis start"""
        self.logger.info(f"🤖 Analyzing clip {clip_id} with Gemini AI...")
    
    def ai_analysis_complete(self, clip_id: str, titles_count: int):
        """Log AI analysis completion"""
        self.stats["ai_analyses"] += 1
        self.logger.info(f"🧠 AI generated {titles_count} title options for {clip_id}")
    
    def clip_skipped(self, clip_id: str, reason: str):
        """Log skipped clip"""
        self.logger.debug(f"⏭️  Skipped {clip_id}: {reason}")
    
    def error(self, message: str, clip_id: str = None):
        """Log error"""
        self.stats["errors"] += 1
        self.stats["clips_failed"] += 1
        prefix = f"[{clip_id}] " if clip_id else ""
        self.logger.error(f"❌ {prefix}{message}")
    
    def warning(self, message: str):
        """Log warning"""
        self.logger.warning(f"⚠️  {message}")
    
    def info(self, message: str):
        """Log general info"""
        self.logger.info(message)
    
    def debug(self, message: str):
        """Log debug info"""
        self.logger.debug(message)
    
    def run_started(self):
        """Log factory run start"""
        self.logger.info("=" * 50)
        self.logger.info("🏭 Twitch Shorts Factory - Run Started")
        self.logger.info("=" * 50)
    
    def run_completed(self, duration_seconds: float):
        """Log factory run completion with stats"""
        self.logger.info("-" * 50)
        self.logger.info("📊 Run Statistics:")
        self.logger.info(f"   Clips Discovered: {self.stats['clips_discovered']}")
        self.logger.info(f"   Clips Downloaded: {self.stats['clips_downloaded']}")
        self.logger.info(f"   Shorts Created:   {self.stats['clips_processed']}")
        self.logger.info(f"   AI Analyses:      {self.stats['ai_analyses']}")
        self.logger.info(f"   Errors:           {self.stats['errors']}")
        self.logger.info(f"   Duration:         {duration_seconds:.1f}s")
        self.logger.info("=" * 50)
        self.logger.info("🏁 Run Completed")
        self.logger.info("=" * 50)
    
    def reset_stats(self):
        """Reset run statistics"""
        for key in self.stats:
            self.stats[key] = 0
