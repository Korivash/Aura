#!/usr/bin/env python3
"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║   AURA v10.0 - Autonomous Universal Realtime Agent                            ║
║   ─────────────────────────────────────────────────────────────────────────── ║
║   🧠 Gemini AI Brain • 📊 Trend Detection • 🎯 Viral Strategy                 ║
║   📱 Auto TikTok Upload • 💬 Discord Command Center                           ║
╚═══════════════════════════════════════════════════════════════════════════════╝

AURA SYSTEM COMPONENTS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• 🧠 AI Brain      - Gemini 2.5 Flash for trend detection & content strategy
• 🎬 Media Engine  - FFmpeg/MoviePy for video processing
• 🗞 Trend Scraper - Reddit API for viral sports content
• 🤖 Discord HQ    - Real-time logging, commands, analytics
• 📱 Auto-Poster   - TikTok upload automation
• 🔄 Task Engine   - 24/7 crash recovery, scheduling
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import os
import sys
import json
import asyncio
import sqlite3
import traceback
import signal
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional, List, Tuple
from enum import Enum
from contextlib import suppress

# Setup paths
sys.path.insert(0, str(Path(__file__).parent))
from dotenv import load_dotenv
load_dotenv()

import discord
from discord.ext import commands, tasks
from discord import app_commands

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════════════════════

VERSION = "10.0"
BOT_NAME = "AURA"
OWNER_ID = 157313651001393152
ADMIN_IDS = {OWNER_ID}
BASE_DIR = Path(__file__).parent
CONFIG_FILE = BASE_DIR / "config.json"
STATE_FILE = BASE_DIR / "state.json"
LOG_FILE = BASE_DIR / "logs" / "aura.log"
DB_FILE = BASE_DIR / "database" / "learning.db"

# Ensure directories exist
(BASE_DIR / "logs").mkdir(exist_ok=True)
(BASE_DIR / "database").mkdir(exist_ok=True)

# ═══════════════════════════════════════════════════════════════════════════════
# LOGGING SETUP
# ═══════════════════════════════════════════════════════════════════════════════

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger('EMG')

def log(level: str, msg: str, **kwargs):
    """Unified logging"""
    icons = {
        "INFO": "ℹ️", "SUCCESS": "✅", "WARNING": "⚠️", "ERROR": "❌",
        "TIKTOK": "📱", "CYCLE": "🔄", "SYSTEM": "🔧", "CRASH": "💥",
        "RECOVER": "🔄", "RATE": "🚦"
    }
    icon = icons.get(level, "📝")
    extra = " | ".join([f"{k}={v}" for k, v in kwargs.items()])
    full_msg = f"{icon} {level} | {msg}" + (f" | {extra}" if extra else "")
    
    if level == "ERROR" or level == "CRASH":
        logger.error(full_msg)
    elif level == "WARNING":
        logger.warning(full_msg)
    else:
        logger.info(full_msg)

# ═══════════════════════════════════════════════════════════════════════════════
# RATE LIMITING
# ═══════════════════════════════════════════════════════════════════════════════

class AccountAge(Enum):
    NEW = "new"
    WARMING = "warming"
    ESTABLISHED = "established"
    MATURE = "mature"

RATE_LIMITS = {
    AccountAge.NEW: {"max_per_day": 3, "min_minutes": 120},
    AccountAge.WARMING: {"max_per_day": 5, "min_minutes": 90},
    AccountAge.ESTABLISHED: {"max_per_day": 8, "min_minutes": 60},
    AccountAge.MATURE: {"max_per_day": 12, "min_minutes": 30},
}

HASHTAGS = {
    "always": ["fyp", "foryou", "viral", "sports"],
    "nba": ["nba", "basketball", "hoops", "nbahighlights"],
    "nfl": ["nfl", "football", "touchdown", "nflhighlights"],
    "soccer": ["soccer", "football", "goal", "futbol"],
    "mma": ["ufc", "mma", "knockout", "fighting"],
    "baseball": ["mlb", "baseball", "homerun"],
    "hockey": ["nhl", "hockey", "icehockey"],
    "sports_general": ["sports", "highlights", "clutch"],
    "motorsports": ["f1", "racing", "nascar"],
    "golf": ["golf", "pga", "holeinone"],
    "tennis": ["tennis", "wimbledon", "atp"],
    "extreme_sports": ["extremesports", "skateboarding", "surfing"],
    "wrestling": ["wrestling", "wwe", "prowrestling"],
}

# ═══════════════════════════════════════════════════════════════════════════════
# STATE MANAGEMENT
# ═══════════════════════════════════════════════════════════════════════════════

class StateManager:
    """Persistent state that survives crashes"""
    
    def __init__(self, path: Path):
        self.path = path
        self.data = self._load()
    
    def _load(self) -> dict:
        if self.path.exists():
            try:
                with open(self.path) as f:
                    return json.load(f)
            except:
                pass
        return {
            "cycles": 0,
            "uploads": 0,
            "failed_uploads": 0,
            "last_upload_time": None,
            "last_upload_date": None,
            "uploads_today": 0,
            "total_views": 0,
            "crashes": 0,
            "last_crash": None,
            "uptime_start": None,
        }
    
    def save(self):
        try:
            with open(self.path, 'w') as f:
                json.dump(self.data, f, indent=2)
        except Exception as e:
            log("ERROR", f"State save failed: {e}")
    
    def get(self, key, default=None):
        return self.data.get(key, default)
    
    def set(self, key, value):
        self.data[key] = value
        self.save()
    
    def increment(self, key, amount=1):
        self.data[key] = self.data.get(key, 0) + amount
        self.save()

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIG MANAGEMENT
# ═══════════════════════════════════════════════════════════════════════════════

class ConfigManager:
    """Configuration with rate limiting"""
    
    DEFAULT = {
        "account_created_date": None,
        "min_virality_score": 6,
        "content_cycle_minutes": 45,
        "clips_per_cycle": 10,
        "viral_ratio": 1.0,  # 100% viral sports content (no Twitch)
        "min_views_twitch": 1500,
        "twitch_streamers": [],
        "favorite_categories": ["nba", "nfl", "mma", "soccer", "sports_general"],  # Sports focused
        "log_channel": None,
        "blacklist": [],
    }
    
    def __init__(self, path: Path):
        self.path = path
        self.config = self.DEFAULT.copy()
        self._load()
    
    def _load(self):
        if self.path.exists():
            try:
                with open(self.path) as f:
                    self.config.update(json.load(f))
            except:
                pass
    
    def save(self):
        with open(self.path, 'w') as f:
            json.dump(self.config, f, indent=2)
    
    def get(self, key, default=None):
        return self.config.get(key, default)
    
    def set(self, key, value):
        self.config[key] = value
        self.save()
    
    def get_account_age(self) -> AccountAge:
        created = self.config.get("account_created_date")
        if not created:
            return AccountAge.NEW
        try:
            days = (datetime.now() - datetime.fromisoformat(created)).days
            if days <= 3: return AccountAge.NEW
            elif days <= 7: return AccountAge.WARMING
            elif days <= 14: return AccountAge.ESTABLISHED
            return AccountAge.MATURE
        except:
            return AccountAge.NEW
    
    def get_rate_limits(self) -> dict:
        return RATE_LIMITS[self.get_account_age()]

# ═══════════════════════════════════════════════════════════════════════════════
# DISCORD LOGGER
# ═══════════════════════════════════════════════════════════════════════════════

class DiscordLogger:
    """Send logs to Discord channel"""
    
    def __init__(self, bot):
        self.bot = bot
        self.channel = None
    
    async def init(self, channel_id):
        if channel_id:
            self.channel = self.bot.get_channel(int(channel_id))
    
    async def send(self, title: str, description: str = "", color: int = 0x00f2ea, **fields):
        if not self.channel:
            return
        try:
            e = discord.Embed(title=title, description=description, color=color, timestamp=datetime.now(timezone.utc))
            for k, v in list(fields.items())[:6]:
                e.add_field(name=k, value=str(v)[:100], inline=True)
            await self.channel.send(embed=e)
        except:
            pass
    
    async def upload_success(self, title: str, today: int, max_today: int):
        await self.send("📱 Upload Success", title[:60], 0x2ecc71, Today=f"{today}/{max_today}")
    
    async def upload_failed(self, title: str, error: str):
        await self.send("❌ Upload Failed", f"{title[:40]}\n```{error[:100]}```", 0xe74c3c)
    
    async def cycle_complete(self, num: int, created: int, duration: float):
        await self.send(f"🔄 Cycle #{num}", f"Created {created} shorts in {duration:.0f}s", 0x3498db)
    
    async def crash_report(self, error: str, crashes: int):
        await self.send("💥 Crash Recovered", f"```{error[:200]}```", 0xe74c3c, TotalCrashes=crashes)
    
    async def system(self, event: str, details: str = ""):
        await self.send(f"🔧 {event}", details, 0x95a5a6)
    
    async def sports_report(self, embed_data: dict):
        """Send sports intelligence report to Discord"""
        if not self.channel or not embed_data:
            return
        try:
            e = discord.Embed(
                title=embed_data.get("title", "🏆 Sports Report"),
                description=embed_data.get("description", ""),
                color=embed_data.get("color", 0x00f2ea),
                timestamp=datetime.now(timezone.utc)
            )
            for field in embed_data.get("fields", [])[:10]:
                e.add_field(
                    name=field.get("name", ""),
                    value=field.get("value", "")[:1024],
                    inline=field.get("inline", False)
                )
            if embed_data.get("footer"):
                e.set_footer(text=embed_data["footer"])
            await self.channel.send(embed=e)
        except Exception as ex:
            log("WARNING", f"Failed to send sports report: {ex}")
        await self.send(f"🔧 {event}", details, 0x95a5a6)

# ═══════════════════════════════════════════════════════════════════════════════
# MAIN BOT
# ═══════════════════════════════════════════════════════════════════════════════

class AURA(commands.Bot):
    """
    AURA - Autonomous Universal Realtime Agent
    Main bot with AI brain, trend detection, and auto-posting
    """
    
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix='/', intents=intents)
        
        self.state = StateManager(STATE_FILE)
        self.config = ConfigManager(CONFIG_FILE)
        
        # Components
        self.factory = None
        self.tiktok = None
        self.youtube = None  # YouTube Shorts uploader
        self.aura_brain = None  # Gemini AI Brain
        self.discord_log = None  # Will be initialized with AURA logger
        
        self._running = False
        self._shutdown = False
        
        # Track start time
        self.state.set("uptime_start", datetime.now().isoformat())
    
    def get_ready_shorts(self) -> List:
        """Get shorts ready for upload"""
        if not self.factory:
            return []
        
        clips = []
        blacklist = self.config.get("blacklist", [])
        
        for clip in self.factory.db.get_clips_by_status('processed'):
            if not clip.short_file_path or not Path(clip.short_file_path).exists():
                continue
            
            # Check blacklist
            title = (clip.ai_analysis or {}).get('titles', [clip.title])[0].lower()
            if any(word.lower() in title for word in blacklist):
                continue
            
            clips.append(clip)
        
        # Sort by virality score
        clips.sort(key=lambda c: (c.ai_analysis or {}).get('virality_score', 0), reverse=True)
        return clips
    
    def can_upload(self) -> Tuple[bool, str]:
        """Check rate limits"""
        limits = self.config.get_rate_limits()
        today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
        
        # Reset daily counter
        if self.state.get("last_upload_date") != today:
            self.state.set("uploads_today", 0)
            self.state.set("last_upload_date", today)
        
        # Check daily limit
        uploads_today = self.state.get("uploads_today", 0)
        if uploads_today >= limits["max_per_day"]:
            return False, f"Daily limit ({uploads_today}/{limits['max_per_day']})"
        
        # Check time gap
        last_time = self.state.get("last_upload_time")
        if last_time:
            try:
                last = datetime.fromisoformat(last_time)
                minutes = (datetime.now(timezone.utc) - last).total_seconds() / 60
                if minutes < limits["min_minutes"]:
                    return False, f"Too soon ({int(minutes)}m/{limits['min_minutes']}m)"
            except:
                pass
        
        return True, "OK"
    
    def record_upload(self, success: bool):
        """Record upload attempt"""
        if success:
            self.state.increment("uploads")
            self.state.increment("uploads_today")
            self.state.set("last_upload_time", datetime.now(timezone.utc).isoformat())
        else:
            self.state.increment("failed_uploads")
    
    def delete_flagged_video(self, clip) -> bool:
        """Delete a flagged video and log it"""
        try:
            video_path = Path(clip.short_file_path)
            title = (clip.ai_analysis or {}).get('titles', [clip.title])[0][:50]
            
            # Log to flagged videos file
            flagged_log = BASE_DIR / "logs" / "flagged_videos.log"
            with open(flagged_log, 'a') as f:
                f.write(f"{datetime.now().isoformat()} | {clip.clip_id} | {title} | {video_path}\n")
            
            # Delete the video file
            if video_path.exists():
                video_path.unlink()
                log("WARNING", f"Deleted flagged video: {video_path.name}")
            
            # Update status in database
            clip.status = 'flagged'
            if self.factory:
                self.factory.db.update_clip(clip)
            
            return True
        except Exception as e:
            log("ERROR", f"Failed to delete flagged video: {e}")
            return False
    
    async def do_upload(self, clip, bypass_limits: bool = False) -> Tuple[bool, str]:
        """Perform upload"""
        if not self.tiktok and not self.youtube:
            return False, "No uploaders available"
        
        if not bypass_limits:
            can, reason = self.can_upload()
            if not can:
                return False, reason
        
        analysis = clip.ai_analysis or {}
        title = analysis.get('titles', [clip.title])[0][:100]
        category = analysis.get('category', 'sports')
        video_path = Path(clip.short_file_path)
        
        # Build hashtags
        hashtags = HASHTAGS.get("always", []).copy()
        hashtags.extend(HASHTAGS.get(category, [])[:3])
        
        # Check dualpost settings
        upload_tiktok = self.config.get("upload_tiktok", True)
        upload_youtube = self.config.get("upload_youtube", True)
        
        results = {"tiktok": None, "youtube": None}
        
        # ═══════════════════════════════════════════════════════════════
        # UPLOAD TO TIKTOK
        # ═══════════════════════════════════════════════════════════════
        if upload_tiktok and self.tiktok and self.tiktok.check_cookies_valid():
            log("TIKTOK", f"Uploading: {title[:40]}...")
            try:
                result = await self.tiktok.upload(video_path, title, hashtags)
                results["tiktok"] = result
                
                if result.success:
                    log("SUCCESS", "📱 TikTok upload successful!")
                elif result.flagged:
                    log("WARNING", f"📱 TikTok flagged: {title[:40]}")
                else:
                    log("ERROR", f"📱 TikTok failed: {result.error}")
            except Exception as e:
                log("ERROR", f"📱 TikTok exception: {e}")
        elif upload_tiktok:
            log("INFO", "📱 TikTok enabled but not ready (no cookies)")
        
        # ═══════════════════════════════════════════════════════════════
        # UPLOAD TO YOUTUBE
        # ═══════════════════════════════════════════════════════════════
        if upload_youtube and self.youtube and self.youtube.check_cookies_valid():
            log("YOUTUBE", f"Uploading: {title[:40]}...")
            try:
                description = analysis.get('description', f"Watch this amazing {category} moment!")
                result = await self.youtube.upload(video_path, title, description, hashtags)
                results["youtube"] = result
                
                if result.success:
                    log("SUCCESS", f"📺 YouTube upload successful! {result.video_url}")
                else:
                    log("ERROR", f"📺 YouTube failed: {result.error}")
            except Exception as e:
                log("ERROR", f"📺 YouTube exception: {e}")
        elif upload_youtube:
            log("INFO", "📺 YouTube enabled but not ready (no cookies)")
        
        # ═══════════════════════════════════════════════════════════════
        # DETERMINE OVERALL SUCCESS
        # ═══════════════════════════════════════════════════════════════
        tiktok_ok = results["tiktok"] and results["tiktok"].success
        youtube_ok = results["youtube"] and results["youtube"].success
        any_success = tiktok_ok or youtube_ok
        
        if any_success:
            self.record_upload(True)
            clip.status = 'uploaded'
            self.factory.db.update_clip(clip)
            
            limits = self.config.get_rate_limits()
            today = self.state.get("uploads_today", 0)
            
            platforms = []
            if tiktok_ok: platforms.append("TikTok")
            if youtube_ok: platforms.append("YouTube")
            
            log("SUCCESS", f"Uploaded to {', '.join(platforms)}! {today}/{limits['max_per_day']} today")
            await self.discord_log.upload_success(f"[{', '.join(platforms)}] {title}", today, limits['max_per_day'])
            return True, ""
        
        # Handle flagged content (TikTok specific)
        if results["tiktok"] and results["tiktok"].flagged:
            log("WARNING", f"Content FLAGGED: {title[:40]}")
            self.delete_flagged_video(clip)
            await self.discord_log.upload_failed(title, "Content flagged - deleted")
            return False, "flagged"
        
        # Both failed
        self.record_upload(False)
        errors = []
        if results["tiktok"]: errors.append(f"TikTok: {results['tiktok'].error}")
        if results["youtube"]: errors.append(f"YouTube: {results['youtube'].error}")
        error_msg = "; ".join(errors) or "Upload failed"
        
        log("ERROR", f"Failed: {error_msg[:100]}")
        await self.discord_log.upload_failed(title, error_msg[:100])
        return False, error_msg
    
    async def setup_hook(self):
        log("SYSTEM", f"Initializing {BOT_NAME} v{VERSION}...")
        
        # Load factory
        try:
            from factory import ShortsFactory
            self.factory = ShortsFactory()
            log("SUCCESS", "Factory loaded")
        except Exception as e:
            log("ERROR", f"Factory failed: {e}")
        
        # Load TikTok uploader
        try:
            from services.tiktok_uploader import HybridTikTokManager
            self.tiktok = HybridTikTokManager(cookies_file=BASE_DIR / "tiktok_cookies.json")
            log("SUCCESS", f"📱 TikTok loaded")
        except Exception as e:
            log("WARNING", f"TikTok failed: {e}")
        
        # Load YouTube uploader
        try:
            from services.youtube_uploader import HybridYouTubeManager
            self.youtube = HybridYouTubeManager(cookies_file=BASE_DIR / "youtube_cookies.json")
            if self.youtube.check_cookies_valid():
                log("SUCCESS", "📺 YouTube loaded (cookies valid)")
            else:
                log("WARNING", "📺 YouTube loaded (no cookies - run /youtube-login)")
        except Exception as e:
            log("WARNING", f"YouTube failed: {e}")
            self.youtube = None
        
        # Load AURA Brain (Gemini AI)
        try:
            from services.aura_brain import AuraBrain
            self.aura_brain = AuraBrain(memory_file=BASE_DIR / "aura_memory.json")
            if self.aura_brain.is_available:
                log("SUCCESS", f"🧠 AURA Brain loaded (Gemini 2.5 Flash) | {len(self.aura_brain.memory.data['learnings'])} learnings")
            else:
                log("WARNING", "🧠 AURA Brain loaded (no API key)")
        except Exception as e:
            log("WARNING", f"AURA Brain failed: {e}")
        
        # Load AURA Discord Logger
        try:
            from services.aura_discord import AuraDiscordLogger
            self.discord_log = AuraDiscordLogger(self)
            log("SUCCESS", "📊 AURA Discord Logger loaded")
            
            # Set up Discord callback for AURA Brain learning logs
            if self.aura_brain:
                async def brain_discord_callback(title: str, content: str, color: int):
                    await self.discord_log.log_ai_thought(title, content, color)
                self.aura_brain.set_discord_callback(brain_discord_callback)
                
        except Exception as e:
            log("WARNING", f"AURA Discord Logger failed: {e}")
            # Fallback to basic logger
            self.discord_log = DiscordLogger(self)
        
        await self._register_commands()
        
        # Sync commands
        guild_id = os.getenv('DISCORD_GUILD_ID')
        if guild_id:
            guild = discord.Object(id=int(guild_id))
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            log("SUCCESS", f"Synced {len(synced)} commands")
    
    async def on_ready(self):
        age = self.config.get_account_age()
        limits = self.config.get_rate_limits()
        
        print(f"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║   🧠 AURA v{VERSION} - ONLINE                                                   ║
║   ─────────────────────────────────────────────────────────────────────────── ║
║   Account: {age.value.upper():12} │ Daily Limit: {limits['max_per_day']}/day                       ║
║   AI Brain: {'ACTIVE' if self.aura_brain and self.aura_brain.is_available else 'OFFLINE':12} │ Crashes Recovered: {self.state.get('crashes', 0)}                   ║
╚═══════════════════════════════════════════════════════════════════════════════╝
        """)
        
        # Initialize Discord logger with channel config
        channel_config = {
            'commands': self.config.get("log_channel"),
            'logs': self.config.get("aura_logs_channel"),
            'trends': self.config.get("aura_trends_channel"),
            'brain': self.config.get("aura_brain_channel"),
            'stats': self.config.get("aura_stats_channel"),
        }
        await self.discord_log.init(channel_config)
        await self.discord_log.log_system("AURA Online", f"v{VERSION} - All systems operational", "SUCCESS")
        
        # Start task loops
        self.content_loop.start()
        self.upload_loop.start()
        self.status_loop.start()
        self.watchdog_loop.start()
        self.analytics_loop.start()
        
        log("SUCCESS", "🚀 AURA fully operational")
    
    async def on_error(self, event, *args, **kwargs):
        """Global error handler"""
        error = traceback.format_exc()
        log("CRASH", f"Event error in {event}: {error[:200]}")
        self.state.increment("crashes")
        self.state.set("last_crash", datetime.now().isoformat())
        await self.discord_log.log_error(error[:500], f"Event: {event}")
    
    # ═══════════════════════════════════════════════════════════════════════════
    # TASK LOOPS WITH ERROR ISOLATION
    # ═══════════════════════════════════════════════════════════════════════════
    
    @tasks.loop(minutes=3)
    async def status_loop(self):
        try:
            limits = self.config.get_rate_limits()
            today = self.state.get("uploads_today", 0)
            await self.change_presence(
                activity=discord.Activity(
                    type=discord.ActivityType.watching,
                    name=f"📱 {today}/{limits['max_per_day']} today"
                )
            )
        except Exception as e:
            log("WARNING", f"Status loop error: {e}")
    
    @status_loop.before_loop
    async def before_status(self):
        await self.wait_until_ready()
    
    @tasks.loop(minutes=45)
    async def content_loop(self):
        if not self.factory or self._running:
            return
        
        self._running = True
        start = datetime.now()
        
        try:
            self.state.increment("cycles")
            cycle_num = self.state.get("cycles")
            log("CYCLE", f"#{cycle_num} starting...")
            
            # ═══════════════════════════════════════════════════════════════
            # 🚦 CHECK RATE LIMITS FIRST
            # ═══════════════════════════════════════════════════════════════
            can_upload, rate_reason = self.can_upload()
            at_max_uploads = "Daily limit" in rate_reason if rate_reason else False
            
            if at_max_uploads:
                log("INFO", f"📊 At daily limit - entering RESEARCH MODE")
                await self.discord_log.log_system(
                    "🔬 Research Mode Active",
                    "Daily upload limit reached. AURA will research and learn without downloading."
                )
            
            # ═══════════════════════════════════════════════════════════════
            # 🧠 AURA BRAIN - Detect trends and strategize (ALWAYS runs)
            # ═══════════════════════════════════════════════════════════════
            research_categories = self.config.get("favorite_categories", ["nba", "nfl", "mma", "soccer", "sports_general"])
            trend_search_terms = []
            top_trend = None
            
            if self.aura_brain and self.aura_brain.is_available:
                try:
                    log("INFO", "🧠 AURA Brain analyzing trends...")
                    
                    # Detect trends
                    trends = await self.aura_brain.detect_trends(research_categories)
                    
                    if trends:
                        # Log trends to Discord
                        trends_embed = self.aura_brain.format_trends_embed()
                        await self.discord_log.log_trends(trends_embed)
                        
                        # Log top trend alert
                        top_trend = trends[0]
                        await self.discord_log.log_trend_alert(
                            top_trend.topic, 
                            top_trend.virality_score,
                            top_trend.category,
                            top_trend.reason
                        )
                        
                        # Collect search terms from top trends for targeted searching
                        for t in trends[:3]:
                            trend_search_terms.extend(t.search_terms)
                        trend_search_terms = list(set(trend_search_terms))[:10]
                        
                        # Generate content idea for top trend
                        idea = await self.aura_brain.generate_content_idea(top_trend)
                        if idea:
                            idea_embed = self.aura_brain.format_idea_embed(idea)
                            await self.discord_log.log_content_idea(idea_embed)
                            
                            # Log AI thought process
                            await self.discord_log.log_ai_thought(
                                "Content Strategy",
                                f"Targeting '{top_trend.topic}' ({top_trend.virality_score}/100)\n\n"
                                f"**Approach:** {idea.discussion_summary[:300]}",
                                idea.predicted_virality_score
                            )
                        
                        # Update categories based on AI recommendations
                        top_categories = list(set([t.category for t in trends[:5]]))
                        if top_categories:
                            research_categories = top_categories
                            log("INFO", f"🎯 AURA recommends: {', '.join(research_categories)}")
                        
                        log("INFO", f"📈 Top trend: {top_trend.topic} ({top_trend.virality_score}/100)")
                        log("INFO", f"🔍 Search terms: {', '.join(trend_search_terms[:5])}")
                    
                except Exception as e:
                    log("WARNING", f"AURA Brain error: {e}")
                    await self.discord_log.log_error(str(e), "AURA Brain trend detection")
            
            # ═══════════════════════════════════════════════════════════════
            # 🔍 TREND SEARCH - Find content matching detected trends
            # ═══════════════════════════════════════════════════════════════
            trend_videos = []
            if top_trend and trend_search_terms:
                try:
                    from services.viral_discovery import TrendSearcher
                    searcher = TrendSearcher()
                    
                    log("INFO", f"🔍 Searching for trend: {top_trend.topic[:50]}...")
                    trend_videos = searcher.search_for_trend(
                        trend_topic=top_trend.topic,
                        search_terms=trend_search_terms,
                        category=top_trend.category,
                        min_score=500,
                        max_results=5
                    )
                    
                    if trend_videos:
                        log("INFO", f"📋 Found {len(trend_videos)} videos matching trend!")
                        await self.discord_log.log_ai_thought(
                            "Trend Search Results",
                            f"Found {len(trend_videos)} videos for '{top_trend.topic[:40]}'\n" +
                            "\n".join([f"• {v.title[:50]} ({v.score:,} upvotes)" for v in trend_videos[:3]]),
                            top_trend.virality_score
                        )
                except Exception as e:
                    log("WARNING", f"Trend search error: {e}")
            
            # ═══════════════════════════════════════════════════════════════
            # 🔬 RESEARCH MODE - Skip downloading if at daily limit
            # ═══════════════════════════════════════════════════════════════
            if at_max_uploads:
                log("INFO", "🔬 Research mode - skipping downloads")
                
                if self.aura_brain and self.aura_brain.is_available:
                    research_results = await self.aura_brain.research_mode()
                    
                    if research_results.get('insights'):
                        await self.discord_log.log_ai_thought(
                            "🔬 Research Insights",
                            "\n".join([f"• {i}" for i in research_results.get('insights', [])[:3]]),
                            0
                        )
                    
                    # Log brain stats
                    stats_embed = self.aura_brain.format_stats_embed()
                    await self.discord_log.log_brain_stats(stats_embed)
                
                duration = (datetime.now() - start).total_seconds()
                log("CYCLE", f"#{cycle_num} research mode complete in {duration:.0f}s")
                return  # Skip downloading
            
            # ═══════════════════════════════════════════════════════════════
            # 🎬 MEDIA ENGINE - Process content (only if not at limit)
            # ═══════════════════════════════════════════════════════════════
            results = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.factory.run(
                    min_views=self.config.get("min_views_twitch", 1500),
                    max_clips=self.config.get("clips_per_cycle", 10),
                    include_viral=True,
                    viral_categories=research_categories,
                    viral_ratio=self.config.get("viral_ratio", 1.0),
                    extra_viral_content=trend_videos,  # Include trend-matched videos
                )
            )
            
            duration = (datetime.now() - start).total_seconds()
            log("CYCLE", f"#{cycle_num} done: {len(results)} shorts in {duration:.0f}s")
            await self.discord_log.log_cycle_complete(cycle_num, len(results), duration)
            
        except Exception as e:
            log("ERROR", f"Content loop error: {e}")
            traceback.print_exc()
            await self.discord_log.log_error(str(e), traceback.format_exc()[:500])
        finally:
            self._running = False
    
    @content_loop.before_loop
    async def before_content(self):
        await self.wait_until_ready()
        await asyncio.sleep(10)
    
    @tasks.loop(minutes=60)
    async def upload_loop(self):
        if not self.factory or not self.tiktok:
            return
        
        try:
            can, reason = self.can_upload()
            if not can:
                log("RATE", f"Blocked: {reason}")
                return
            
            clips = self.get_ready_shorts()
            if not clips:
                log("INFO", "No shorts ready")
                return
            
            # Get best clip above threshold
            min_score = self.config.get("min_virality_score", 6)
            for clip in clips:
                score = (clip.ai_analysis or {}).get('virality_score', 0)
                if score >= min_score:
                    success, error = await self.do_upload(clip)
                    
                    # If flagged, try the next video
                    if error == "flagged":
                        log("INFO", "Trying next video after flagged content...")
                        continue
                    
                    # Otherwise stop (success or other error)
                    break
            
        except Exception as e:
            log("ERROR", f"Upload loop error: {e}")
            traceback.print_exc()
    
    @upload_loop.before_loop
    async def before_upload(self):
        await self.wait_until_ready()
        await asyncio.sleep(120)
    
    @tasks.loop(minutes=90)
    async def analytics_loop(self):
        """Check TikTok analytics and detect shadow bans"""
        if not self.aura_brain:
            return
        
        try:
            log("ANALYTICS", "📊 Checking video analytics...")
            
            # Get uploads that need checking (older than 1 hour)
            uploads_to_check = self.aura_brain.get_uploads_needing_check()
            
            if not uploads_to_check:
                log("ANALYTICS", "No uploads need checking")
                return
            
            log("ANALYTICS", f"Checking {len(uploads_to_check)} uploads...")
            
            # Try to fetch analytics
            try:
                from services.tiktok_analytics import TikTokAnalyticsScraper, TikTokVideoStats
                from services.aura_brain import AuraAnalytics
                
                scraper = TikTokAnalyticsScraper()
                analytics_result = await scraper.fetch_analytics()
                
                if analytics_result.get("success"):
                    # Report account stats
                    if analytics_result.get("account"):
                        acc = analytics_result["account"]
                        await self.discord_log.log_system_message(
                            "📊 TikTok Analytics",
                            f"**Followers:** {acc.followers:,}\n"
                            f"**Total Views:** {acc.total_views:,}\n"
                            f"**Total Likes:** {acc.total_likes:,}",
                            0x00f2ea
                        )
                    
                    # Check each video
                    video_stats = {v.video_id: v for v in analytics_result.get("videos", [])}
                    
                    for upload in uploads_to_check:
                        video_id = upload.get("video_id", "")
                        title = upload.get("title", "Unknown")
                        
                        # Get stats for this video
                        stats = video_stats.get(video_id)
                        
                        if stats:
                            views = stats.views
                            likes = stats.likes
                            comments = stats.comments
                            shares = stats.shares
                        else:
                            # Couldn't find stats - assume 0
                            views = likes = comments = shares = 0
                        
                        # Update memory
                        self.aura_brain.memory.update_video_stats(
                            video_id, views, likes, comments, shares
                        )
                        
                        # Check for shadow ban (0 views after 1+ hour)
                        upload_time = datetime.fromisoformat(upload["upload_time"])
                        if views == 0 and (datetime.now() - upload_time).total_seconds() > 3600:
                            # Shadow banned!
                            await self.aura_brain.analyze_shadow_ban(video_id, title)
                            
                            log("WARNING", f"🚫 Shadow ban detected: {title[:40]}")
                            
                            # TODO: Delete the video from TikTok
                            await self.discord_log.log_system_message(
                                "🚫 Shadow Ban Detected",
                                f"**Video:** {title[:50]}\n"
                                f"**Views:** 0 after 1+ hour\n"
                                f"**Action:** Marked for deletion",
                                0xe74c3c
                            )
                        else:
                            # Learn from performance
                            analytics = AuraAnalytics(
                                video_id=video_id,
                                title=title,
                                views=views,
                                likes=likes,
                                comments=comments,
                                shares=shares,
                                upload_time=upload["upload_time"],
                                category=upload.get("category", "sports"),
                                hashtags=upload.get("hashtags", [])
                            )
                            
                            await self.aura_brain.learn_from_performance(analytics)
                            
                            log("ANALYTICS", f"📈 {title[:30]}: {views:,} views, {likes:,} likes")
                
                else:
                    log("WARNING", f"Analytics fetch failed: {analytics_result.get('error')}")
                    
            except ImportError:
                log("WARNING", "TikTok analytics module not available")
            except Exception as e:
                log("WARNING", f"Analytics error: {e}")
            
            # Log brain stats
            if self.aura_brain:
                stats_embed = self.aura_brain.format_stats_embed()
                await self.discord_log.log_brain_stats(stats_embed)
                
        except Exception as e:
            log("ERROR", f"Analytics loop error: {e}")
    
    @analytics_loop.before_loop
    async def before_analytics(self):
        await self.wait_until_ready()
        await asyncio.sleep(3600)  # Wait 1 hour before first check
    
    @tasks.loop(minutes=5)
    async def watchdog_loop(self):
        """Watchdog to detect hung state"""
        try:
            # Check memory usage (restart if too high)
            import psutil
            process = psutil.Process()
            memory_mb = process.memory_info().rss / 1024 / 1024
            
            if memory_mb > 1000:  # Over 1GB
                log("WARNING", f"High memory: {memory_mb:.0f}MB - scheduling restart")
                # Don't restart immediately, just log
            
        except:
            pass
    
    @watchdog_loop.before_loop
    async def before_watchdog(self):
        await self.wait_until_ready()
    
    # ═══════════════════════════════════════════════════════════════════════════
    # COMMANDS
    # ═══════════════════════════════════════════════════════════════════════════
    
    async def _register_commands(self):
        def owner_check():
            async def pred(i):
                if i.user.id not in ADMIN_IDS:
                    await i.response.send_message("Owner only", ephemeral=True)
                    return False
                return True
            return app_commands.check(pred)
        
        # ─── TikTok ───
        
        @self.tree.command(name="tiktok-login")
        @owner_check()
        async def tiktok_login(i, email: str, password: str):
            """Login to TikTok"""
            await i.response.send_message("📱 Opening browser - complete login there!", ephemeral=True)
            try:
                success = await self.tiktok.setup_with_credentials(email, password)
                await i.followup.send("✅ Logged in!" if success else "❌ Failed", ephemeral=True)
            except Exception as e:
                await i.followup.send(f"❌ {e}", ephemeral=True)
        
        @self.tree.command(name="tiktok-session")
        @owner_check()
        async def tiktok_session(i, session_id: str):
            """Set session cookie"""
            await self.tiktok.setup_with_session_id(session_id)
            await i.response.send_message("✅ Session saved!", ephemeral=True)
        
        @self.tree.command(name="tiktok-status")
        async def tiktok_status(i):
            """Check TikTok status"""
            available = self.tiktok and self.tiktok.is_available
            cookies = self.tiktok and self.tiktok.uploader.check_cookies_valid() if self.tiktok else False
            e = discord.Embed(title="📱 TikTok Status", color=0x2ecc71 if cookies else 0xe74c3c)
            e.add_field(name="Available", value="✅" if available else "❌")
            e.add_field(name="Cookies", value="✅" if cookies else "❌")
            await i.response.send_message(embed=e)
        
        # ─── YouTube ───
        
        @self.tree.command(name="youtube-login")
        @owner_check()
        async def youtube_login(i):
            """Login to YouTube (opens browser)"""
            if not self.youtube:
                await i.response.send_message("❌ YouTube uploader not loaded", ephemeral=True)
                return
            
            await i.response.send_message("📺 Opening browser - log into Google/YouTube, then press Enter in console!", ephemeral=True)
            try:
                success = await asyncio.get_event_loop().run_in_executor(
                    None, self.youtube.interactive_login
                )
                await i.followup.send("✅ YouTube logged in!" if success else "❌ Failed", ephemeral=True)
            except Exception as e:
                await i.followup.send(f"❌ {e}", ephemeral=True)
        
        @self.tree.command(name="youtube-status")
        async def youtube_status(i):
            """Check YouTube status"""
            available = self.youtube is not None
            cookies = self.youtube and self.youtube.check_cookies_valid() if self.youtube else False
            e = discord.Embed(title="📺 YouTube Status", color=0x2ecc71 if cookies else 0xe74c3c)
            e.add_field(name="Available", value="✅" if available else "❌")
            e.add_field(name="Cookies", value="✅" if cookies else "❌ (run /youtube-login)")
            await i.response.send_message(embed=e)
        
        # ─── Dual Post Settings ───
        
        @self.tree.command(name="dualpost")
        @owner_check()
        async def dualpost(i, tiktok: bool = None, youtube: bool = None):
            """Toggle TikTok/YouTube posting. Use: /dualpost tiktok:true youtube:false"""
            current_tiktok = self.config.get("upload_tiktok", True)
            current_youtube = self.config.get("upload_youtube", True)
            
            # If no args, show current status
            if tiktok is None and youtube is None:
                tiktok_status = "✅ ON" if current_tiktok else "❌ OFF"
                youtube_status = "✅ ON" if current_youtube else "❌ OFF"
                tiktok_ready = "✅" if (self.tiktok and self.tiktok.check_cookies_valid()) else "❌"
                youtube_ready = "✅" if (self.youtube and self.youtube.check_cookies_valid()) else "❌"
                
                e = discord.Embed(title="📤 Dual Post Settings", color=0x00f2ea)
                e.add_field(name="📱 TikTok", value=f"Posting: {tiktok_status}\nReady: {tiktok_ready}", inline=True)
                e.add_field(name="📺 YouTube", value=f"Posting: {youtube_status}\nReady: {youtube_ready}", inline=True)
                e.add_field(name="Usage", value="`/dualpost tiktok:true youtube:false`\n`/dualpost tiktok:false` (YouTube only)\n`/dualpost youtube:true` (enable YouTube)", inline=False)
                await i.response.send_message(embed=e)
                return
            
            # Update settings
            if tiktok is not None:
                self.config.set("upload_tiktok", tiktok)
                current_tiktok = tiktok
            if youtube is not None:
                self.config.set("upload_youtube", youtube)
                current_youtube = youtube
            
            platforms = []
            if current_tiktok: platforms.append("📱 TikTok")
            if current_youtube: platforms.append("📺 YouTube")
            
            if not platforms:
                await i.response.send_message("⚠️ Warning: All platforms disabled! Enable at least one.", ephemeral=True)
            else:
                await i.response.send_message(f"✅ Posting to: {', '.join(platforms)}")
        
        # ─── Testing ───
        
        @self.tree.command(name="test-upload")
        @owner_check()
        async def test_upload(i):
            """Test upload (bypasses limits)"""
            clips = self.get_ready_shorts()
            if not clips:
                await i.response.send_message("❌ No shorts ready", ephemeral=True)
                return
            
            clip = clips[0]
            title = (clip.ai_analysis or {}).get('titles', [clip.title])[0][:40]
            await i.response.send_message(f"🧪 Testing upload: {title}...")
            
            success, error = await self.do_upload(clip, bypass_limits=True)
            
            if success:
                await i.followup.send("✅ Test upload success!")
            else:
                await i.followup.send(f"❌ Failed: {error}")
        
        @self.tree.command(name="reset-counters")
        @owner_check()
        async def reset_counters(i):
            """Reset upload counters"""
            self.state.set("uploads_today", 0)
            self.state.set("last_upload_time", None)
            await i.response.send_message("✅ Counters reset!")
        
        # ─── Shorts Management ───
        
        @self.tree.command(name="list-shorts")
        async def list_shorts(i):
            """View ready shorts"""
            clips = self.get_ready_shorts()
            if not clips:
                await i.response.send_message("📭 No shorts ready")
                return
            
            e = discord.Embed(title=f"📹 Ready ({len(clips)})", color=0x3498db)
            for idx, clip in enumerate(clips[:10]):
                analysis = clip.ai_analysis or {}
                title = analysis.get('titles', [clip.title])[0][:35]
                score = analysis.get('virality_score', 0)
                e.add_field(name=f"#{idx+1} | {score}/10", value=title, inline=False)
            await i.response.send_message(embed=e)
        
        @self.tree.command(name="upload-select")
        @owner_check()
        async def upload_select(i, number: int):
            """Upload specific short"""
            clips = self.get_ready_shorts()
            if number < 1 or number > len(clips):
                await i.response.send_message(f"❌ Invalid (1-{len(clips)})", ephemeral=True)
                return
            
            clip = clips[number - 1]
            title = (clip.ai_analysis or {}).get('titles', [clip.title])[0][:40]
            await i.response.send_message(f"📱 Uploading #{number}: {title}...")
            
            success, error = await self.do_upload(clip, bypass_limits=True)
            await i.followup.send("✅ Done!" if success else f"❌ {error}")
        
        # ─── Status ───
        
        @self.tree.command(name="status")
        async def status_cmd(i):
            """View bot status"""
            can, reason = self.can_upload()
            limits = self.config.get_rate_limits()
            age = self.config.get_account_age()
            ready = len(self.get_ready_shorts())
            
            e = discord.Embed(title=f"📱 {BOT_NAME} v{VERSION}", color=0x00f2ea)
            e.add_field(name="Status", value="✅ Ready" if can else f"🚦 {reason}")
            e.add_field(name="Account", value=age.value.upper())
            e.add_field(name="Today", value=f"{self.state.get('uploads_today', 0)}/{limits['max_per_day']}")
            e.add_field(name="Total", value=str(self.state.get('uploads', 0)))
            e.add_field(name="Failed", value=str(self.state.get('failed_uploads', 0)))
            e.add_field(name="Ready", value=f"{ready} shorts")
            e.add_field(name="Crashes", value=str(self.state.get('crashes', 0)))
            e.add_field(name="Cycles", value=str(self.state.get('cycles', 0)))
            await i.response.send_message(embed=e)
        
        # ─── Config ───
        
        @self.tree.command(name="set-account-age")
        @owner_check()
        async def set_account_age(i, days: int):
            """Set account age"""
            created = (datetime.now() - timedelta(days=days)).isoformat()
            self.config.set("account_created_date", created)
            age = self.config.get_account_age()
            limits = self.config.get_rate_limits()
            await i.response.send_message(f"✅ {age.value.upper()} - {limits['max_per_day']}/day")
        
        @self.tree.command(name="set-log-channel")
        @owner_check()
        async def set_log_channel(i, channel: discord.TextChannel):
            """Set log channel"""
            self.config.set("log_channel", channel.id)
            # Pass as dict for AURA Discord Logger
            await self.discord_log.init({'commands': channel.id})
            await i.response.send_message(f"✅ Logs → {channel.mention}")
        
        @self.tree.command(name="blacklist")
        @owner_check()
        async def blacklist_cmd(i, word: str, action: str = "add"):
            """Add/remove blacklisted words"""
            bl = self.config.get("blacklist", [])
            if action == "add":
                if word.lower() not in [w.lower() for w in bl]:
                    bl.append(word.lower())
                    self.config.set("blacklist", bl)
                await i.response.send_message(f"✅ Added: {word}")
            elif action == "remove":
                bl = [w for w in bl if w.lower() != word.lower()]
                self.config.set("blacklist", bl)
                await i.response.send_message(f"✅ Removed: {word}")
            else:
                await i.response.send_message(f"Blacklist: {', '.join(bl) or 'empty'}")
        
        # ─── Brain & Analytics ───
        
        @self.tree.command(name="brain")
        async def brain_cmd(i):
            """View AURA Brain status and learnings"""
            if not self.aura_brain:
                await i.response.send_message("❌ AURA Brain not loaded", ephemeral=True)
                return
            
            stats = self.aura_brain.get_stats()
            embed_data = self.aura_brain.format_stats_embed()
            
            e = discord.Embed(
                title=embed_data.get('title', '🧠 AURA Brain'),
                color=embed_data.get('color', 0x9b59b6)
            )
            
            for field in embed_data.get('fields', []):
                e.add_field(
                    name=field.get('name', ''),
                    value=str(field.get('value', '')),
                    inline=field.get('inline', True)
                )
            
            # Add recent learnings
            recent = self.aura_brain.memory.data['learnings'][-3:]
            if recent:
                learnings_text = "\n".join([f"• {l.get('content', '')[:60]}" for l in recent])
                e.add_field(name="📚 Recent Learnings", value=learnings_text[:1024], inline=False)
            
            await i.response.send_message(embed=e)
        
        @self.tree.command(name="analytics")
        @owner_check()
        async def analytics_cmd(i):
            """Fetch TikTok analytics and check for shadow bans"""
            await i.response.defer()
            
            try:
                from services.tiktok_analytics import TikTokAnalyticsScraper
                
                scraper = TikTokAnalyticsScraper()
                result = await scraper.fetch_analytics()
                
                if result.get("success"):
                    acc = result.get("account")
                    videos = result.get("videos", [])
                    
                    e = discord.Embed(title="📊 TikTok Analytics", color=0x00f2ea)
                    
                    if acc:
                        e.add_field(name="👥 Followers", value=f"{acc.followers:,}", inline=True)
                        e.add_field(name="❤️ Total Likes", value=f"{acc.total_likes:,}", inline=True)
                        e.add_field(name="👁️ Total Views", value=f"{acc.total_views:,}", inline=True)
                    
                    if videos:
                        video_text = "\n".join([f"• {v.views:,} views, {v.likes:,} likes" for v in videos[:5]])
                        e.add_field(name=f"📹 Recent Videos ({len(videos)})", value=video_text or "None", inline=False)
                    
                    await i.followup.send(embed=e)
                else:
                    await i.followup.send(f"❌ Failed: {result.get('error')}")
                    
            except ImportError:
                await i.followup.send("❌ Analytics module not available")
            except Exception as e:
                await i.followup.send(f"❌ Error: {e}")
        
        @self.tree.command(name="research")
        @owner_check()
        async def research_cmd(i):
            """Run AURA Brain research mode"""
            if not self.aura_brain or not self.aura_brain.is_available:
                await i.response.send_message("❌ AURA Brain not available", ephemeral=True)
                return
            
            await i.response.defer()
            
            try:
                results = await self.aura_brain.research_mode()
                
                e = discord.Embed(title="🔬 Research Results", color=0x9b59b6)
                
                if results.get('insights'):
                    e.add_field(
                        name="💡 Insights",
                        value="\n".join([f"• {i}" for i in results['insights'][:3]]),
                        inline=False
                    )
                
                if results.get('recommendations'):
                    e.add_field(
                        name="📋 Recommendations",
                        value="\n".join([f"• {r}" for r in results['recommendations'][:3]]),
                        inline=False
                    )
                
                if results.get('best_categories'):
                    e.add_field(
                        name="🏆 Best Categories",
                        value=", ".join(results['best_categories'][:5]),
                        inline=True
                    )
                
                await i.followup.send(embed=e)
                
            except Exception as e:
                await i.followup.send(f"❌ Error: {e}")
        
        # ─── Control ───
        
        @self.tree.command(name="run-cycle")
        @owner_check()
        async def run_cycle(i):
            """Run content cycle"""
            if self._running:
                await i.response.send_message("Already running", ephemeral=True)
                return
            await i.response.send_message("🔄 Starting cycle...")
            asyncio.create_task(self.content_loop())
        
        @self.tree.command(name="upload-now")
        @owner_check()
        async def upload_now(i):
            """Trigger upload"""
            await i.response.send_message("📱 Checking...")
            asyncio.create_task(self.upload_loop())
        
        @self.tree.command(name="sports-research")
        @owner_check()
        async def sports_research(i):
            """Get AI sports trend research"""
            if not self.aura_brain or not self.aura_brain.is_available:
                await i.response.send_message("❌ AURA Brain not available (check GEMINI_API_KEY)", ephemeral=True)
                return
            
            await i.response.defer()
            
            try:
                # Detect trends using AURA Brain
                trends = await self.aura_brain.detect_trends()
                
                if trends:
                    embed_data = self.aura_brain.format_trends_embed()
                    e = discord.Embed(
                        title=embed_data.get("title", "🔍 AURA Trend Detection"),
                        description=embed_data.get("description", ""),
                        color=embed_data.get("color", 0x00f2ea)
                    )
                    for field in embed_data.get("fields", [])[:10]:
                        e.add_field(
                            name=field.get("name", ""),
                            value=field.get("value", "")[:1024],
                            inline=field.get("inline", False)
                        )
                    if embed_data.get("footer"):
                        e.set_footer(text=embed_data["footer"])
                    await i.followup.send(embed=e)
                    
                    # Also generate a content idea for the top trend
                    if trends[0]:
                        idea = await self.aura_brain.generate_content_idea(trends[0])
                        if idea:
                            idea_embed = self.aura_brain.format_idea_embed(idea)
                            e2 = discord.Embed(
                                title=idea_embed.get("title", "💡 Content Idea"),
                                description=idea_embed.get("description", ""),
                                color=idea_embed.get("color", 0x2ecc71)
                            )
                            for field in idea_embed.get("fields", [])[:6]:
                                e2.add_field(
                                    name=field.get("name", ""),
                                    value=field.get("value", "")[:1024],
                                    inline=field.get("inline", False)
                                )
                            await i.followup.send(embed=e2)
                else:
                    await i.followup.send("❌ No trends found")
            except Exception as e:
                await i.followup.send(f"❌ Error: {e}")
        
        @self.tree.command(name="help")
        async def help_cmd(i):
            """Show commands"""
            e = discord.Embed(title=f"🧠 {BOT_NAME} v{VERSION}", color=0x00f2ea, 
                            description="Autonomous Universal Realtime Agent with Learning AI")
            e.add_field(name="📱 TikTok", value="`/tiktok-login`\n`/tiktok-status`", inline=True)
            e.add_field(name="📺 YouTube", value="`/youtube-login`\n`/youtube-status`", inline=True)
            e.add_field(name="📤 Dual Post", value="`/dualpost`", inline=True)
            e.add_field(name="🧠 AI Brain", value="`/brain`\n`/research`\n`/analytics`", inline=True)
            e.add_field(name="📹 Shorts", value="`/list-shorts`\n`/upload-select`", inline=True)
            e.add_field(name="🧪 Test", value="`/test-upload`\n`/reset-counters`", inline=True)
            e.add_field(name="📊 Status", value="`/status`\n`/set-account-age`", inline=True)
            e.add_field(name="⚡ Control", value="`/run-cycle`\n`/upload-now`\n`/sports-research`", inline=True)
            e.add_field(name="⚙️ Config", value="`/set-log-channel`\n`/blacklist`", inline=True)
            await i.response.send_message(embed=e)
        
        log("SUCCESS", "Commands registered")

# ═══════════════════════════════════════════════════════════════════════════════
# CRASH RECOVERY WRAPPER
# ═══════════════════════════════════════════════════════════════════════════════

class CrashRecoveryRunner:
    """Runs the bot with automatic restart on crashes"""
    
    def __init__(self):
        self.bot = None
        self.should_restart = True
        self.restart_count = 0
        self.max_rapid_restarts = 5
        self.restart_times = []
    
    def handle_signal(self, signum, frame):
        """Graceful shutdown on SIGTERM/SIGINT"""
        log("SYSTEM", "Shutdown signal received")
        self.should_restart = False
        if self.bot:
            asyncio.create_task(self.bot.close())
    
    def run(self):
        """Main run loop with crash recovery"""
        signal.signal(signal.SIGTERM, self.handle_signal)
        signal.signal(signal.SIGINT, self.handle_signal)
        
        token = os.getenv('DISCORD_TOKEN')
        if not token:
            log("ERROR", "DISCORD_TOKEN not found")
            return 1
        
        while self.should_restart:
            try:
                # Check for rapid restart loop
                now = datetime.now()
                self.restart_times = [t for t in self.restart_times if (now - t).seconds < 300]
                
                if len(self.restart_times) >= self.max_rapid_restarts:
                    log("ERROR", "Too many rapid restarts - waiting 5 minutes")
                    time.sleep(300)
                    self.restart_times = []
                
                self.restart_times.append(now)
                self.restart_count += 1
                
                if self.restart_count > 1:
                    log("RECOVER", f"Restart #{self.restart_count}")
                    time.sleep(5)  # Brief pause before restart
                
                # Create and run bot
                self.bot = AURA()
                self.bot.run(token, log_handler=None)
                
            except KeyboardInterrupt:
                log("SYSTEM", "Keyboard interrupt")
                self.should_restart = False
                
            except Exception as e:
                log("CRASH", f"Fatal error: {e}")
                traceback.print_exc()
                
                if self.should_restart:
                    log("RECOVER", "Restarting in 10 seconds...")
                    time.sleep(10)
        
        log("SYSTEM", "Shutdown complete")
        return 0

# ═══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    print("""
╔═══════════════════════════════════════════════════════════════════════════════╗
║                                                                               ║
║     █████╗ ██╗   ██╗██████╗  █████╗                                          ║
║    ██╔══██╗██║   ██║██╔══██╗██╔══██╗                                         ║
║    ███████║██║   ██║██████╔╝███████║                                         ║
║    ██╔══██║██║   ██║██╔══██╗██╔══██║                                         ║
║    ██║  ██║╚██████╔╝██║  ██║██║  ██║                                         ║
║    ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝                                         ║
║                                                                               ║
║    Autonomous Universal Realtime Agent v10.0                                  ║
║    ─────────────────────────────────────────────────────────────────────────  ║
║    🧠 Gemini AI Brain • 📊 Trend Detection • 🎯 Viral Strategy               ║
║    📱 Auto TikTok Upload • 💬 Discord Command Center                         ║
║                                                                               ║
╚═══════════════════════════════════════════════════════════════════════════════╝
    """)
    
    runner = CrashRecoveryRunner()
    return runner.run()

if __name__ == "__main__":
    sys.exit(main())
