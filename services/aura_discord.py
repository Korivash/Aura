"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║   AURA DISCORD LOGGER - Real-Time Monitoring                                  ║
║   ─────────────────────────────────────────────────────────────────────────── ║
║   📊 Multi-Channel Logging • 🧠 AI Discussions • 📈 Analytics                  ║
╚═══════════════════════════════════════════════════════════════════════════════╝

Channel Structure:
  #aura-logs     - Every AI step (creation, upload, error, heartbeat)
  #aura-trends   - Top trending topics Gemini found
  #aura-brain    - AI reasoning and strategy discussions
  #aura-stats    - Daily analytics summary
  #aura-commands - Manual triggers and overrides (main interaction)
"""

import discord
from discord import Embed
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from dataclasses import dataclass


@dataclass
class AuraChannels:
    """Channel IDs for AURA logging"""
    logs: Optional[int] = None      # #aura-logs
    trends: Optional[int] = None    # #aura-trends  
    brain: Optional[int] = None     # #aura-brain
    stats: Optional[int] = None     # #aura-stats
    commands: Optional[int] = None  # #aura-commands (main channel)


class AuraDiscordLogger:
    """
    Multi-channel Discord logger for AURA system.
    Sends different types of logs to appropriate channels.
    """
    
    def __init__(self, bot):
        self.bot = bot
        self.channels = AuraChannels()
        self._channel_cache: Dict[str, discord.TextChannel] = {}
    
    async def init(self, config: Dict[str, int]):
        """Initialize channel IDs from config"""
        self.channels.logs = config.get('logs')
        self.channels.trends = config.get('trends')
        self.channels.brain = config.get('brain')
        self.channels.stats = config.get('stats')
        self.channels.commands = config.get('commands') or config.get('log_channel')
        
        # Cache channels
        for name in ['logs', 'trends', 'brain', 'stats', 'commands']:
            channel_id = getattr(self.channels, name)
            if channel_id:
                try:
                    channel = self.bot.get_channel(int(channel_id))
                    if channel:
                        self._channel_cache[name] = channel
                except:
                    pass
    
    def _get_channel(self, name: str) -> Optional[discord.TextChannel]:
        """Get channel by name, fallback to commands channel"""
        return self._channel_cache.get(name) or self._channel_cache.get('commands')
    
    async def _send_embed(self, channel_name: str, embed: Embed):
        """Send embed to specified channel"""
        channel = self._get_channel(channel_name)
        if channel:
            try:
                await channel.send(embed=embed)
            except Exception as e:
                print(f"[AURA Logger] Failed to send to {channel_name}: {e}")
    
    async def _send_message(self, channel_name: str, content: str):
        """Send text message to specified channel"""
        channel = self._get_channel(channel_name)
        if channel:
            try:
                await channel.send(content)
            except:
                pass
    
    # ═══════════════════════════════════════════════════════════════════════════
    # LOGS CHANNEL - System events
    # ═══════════════════════════════════════════════════════════════════════════
    
    async def log_system(self, event: str, details: str = "", level: str = "INFO"):
        """Log system event"""
        colors = {
            "INFO": 0x3498db,
            "SUCCESS": 0x2ecc71,
            "WARNING": 0xf39c12,
            "ERROR": 0xe74c3c,
            "CRITICAL": 0x8b0000
        }
        icons = {
            "INFO": "ℹ️",
            "SUCCESS": "✅",
            "WARNING": "⚠️",
            "ERROR": "❌",
            "CRITICAL": "💥"
        }
        
        embed = Embed(
            title=f"{icons.get(level, '📝')} {event}",
            description=details[:2000] if details else None,
            color=colors.get(level, 0x95a5a6),
            timestamp=datetime.now(timezone.utc)
        )
        await self._send_embed('logs', embed)
    
    async def log_heartbeat(self, stats: Dict[str, Any]):
        """Log heartbeat with current stats"""
        embed = Embed(
            title="💓 AURA Heartbeat",
            color=0x2ecc71,
            timestamp=datetime.now(timezone.utc)
        )
        for key, value in list(stats.items())[:6]:
            embed.add_field(name=key, value=str(value), inline=True)
        await self._send_embed('logs', embed)
    
    async def log_error(self, error: str, traceback: str = ""):
        """Log error with optional traceback"""
        embed = Embed(
            title="❌ Error Occurred",
            description=f"```{error[:500]}```",
            color=0xe74c3c,
            timestamp=datetime.now(timezone.utc)
        )
        if traceback:
            embed.add_field(
                name="Traceback",
                value=f"```{traceback[:1000]}```",
                inline=False
            )
        await self._send_embed('logs', embed)
    
    # ═══════════════════════════════════════════════════════════════════════════
    # TRENDS CHANNEL - Discovered trends
    # ═══════════════════════════════════════════════════════════════════════════
    
    async def log_trends(self, embed_data: Dict):
        """Log detected trends"""
        embed = Embed(
            title=embed_data.get('title', '🔍 Trends'),
            description=embed_data.get('description', ''),
            color=embed_data.get('color', 0x00f2ea),
            timestamp=datetime.now(timezone.utc)
        )
        for field in embed_data.get('fields', [])[:10]:
            embed.add_field(
                name=field.get('name', ''),
                value=field.get('value', '')[:1024],
                inline=field.get('inline', False)
            )
        if embed_data.get('footer'):
            embed.set_footer(text=embed_data['footer'])
        await self._send_embed('trends', embed)
    
    async def log_trend_alert(self, topic: str, score: int, category: str, reason: str):
        """Log a single high-value trend alert"""
        emoji = "🔴" if score >= 90 else "🔥" if score >= 75 else "📈"
        embed = Embed(
            title=f"{emoji} Trend Alert: {topic[:50]}",
            description=reason[:500],
            color=0xff6b6b if score >= 90 else 0xffa502 if score >= 75 else 0x3498db,
            timestamp=datetime.now(timezone.utc)
        )
        embed.add_field(name="Category", value=category.upper(), inline=True)
        embed.add_field(name="Virality Score", value=f"{score}/100", inline=True)
        await self._send_embed('trends', embed)
    
    # ═══════════════════════════════════════════════════════════════════════════
    # BRAIN CHANNEL - AI reasoning and discussions
    # ═══════════════════════════════════════════════════════════════════════════
    
    async def log_ai_thought(self, title: str, thought: str, confidence: int = None):
        """Log AI reasoning/thought process"""
        embed = Embed(
            title=f"🧠 {title}",
            description=thought[:2000],
            color=0x9b59b6,
            timestamp=datetime.now(timezone.utc)
        )
        if confidence is not None:
            embed.add_field(name="Confidence", value=f"{confidence}%", inline=True)
        await self._send_embed('brain', embed)
    
    async def log_content_idea(self, embed_data: Dict):
        """Log a generated content idea"""
        embed = Embed(
            title=embed_data.get('title', '💡 Content Idea'),
            description=embed_data.get('description', ''),
            color=embed_data.get('color', 0x2ecc71),
            timestamp=datetime.now(timezone.utc)
        )
        for field in embed_data.get('fields', [])[:10]:
            embed.add_field(
                name=field.get('name', ''),
                value=field.get('value', '')[:1024],
                inline=field.get('inline', False)
            )
        if embed_data.get('footer'):
            embed.set_footer(text=embed_data['footer'])
        await self._send_embed('brain', embed)
    
    async def log_strategy_update(self, strategy: str, changes: List[str]):
        """Log strategy updates from AI learning"""
        embed = Embed(
            title="🎯 Strategy Update",
            description=strategy[:500],
            color=0x1abc9c,
            timestamp=datetime.now(timezone.utc)
        )
        if changes:
            embed.add_field(
                name="Changes",
                value='\n'.join([f"• {c}" for c in changes[:5]]),
                inline=False
            )
        await self._send_embed('brain', embed)
    
    # ═══════════════════════════════════════════════════════════════════════════
    # STATS CHANNEL - Analytics and performance
    # ═══════════════════════════════════════════════════════════════════════════
    
    async def log_daily_stats(self, stats: Dict[str, Any]):
        """Log daily performance summary"""
        embed = Embed(
            title="📊 Daily Performance Summary",
            color=0x3498db,
            timestamp=datetime.now(timezone.utc)
        )
        
        # Add stats fields
        if 'uploads' in stats:
            embed.add_field(name="📤 Uploads", value=str(stats['uploads']), inline=True)
        if 'views' in stats:
            embed.add_field(name="👀 Views", value=f"{stats['views']:,}", inline=True)
        if 'likes' in stats:
            embed.add_field(name="❤️ Likes", value=f"{stats['likes']:,}", inline=True)
        if 'best_video' in stats:
            embed.add_field(name="🏆 Best Video", value=stats['best_video'][:50], inline=False)
        if 'insights' in stats:
            embed.add_field(name="💡 Insights", value=stats['insights'][:500], inline=False)
        
        await self._send_embed('stats', embed)
    
    async def log_brain_stats(self, embed_data: Dict):
        """Log AURA Brain statistics and learnings"""
        embed = Embed(
            title=embed_data.get('title', '🧠 AURA Brain Status'),
            description=embed_data.get('description', ''),
            color=embed_data.get('color', 0x9b59b6),
            timestamp=datetime.now(timezone.utc)
        )
        for field in embed_data.get('fields', [])[:10]:
            embed.add_field(
                name=field.get('name', ''),
                value=str(field.get('value', ''))[:1024],
                inline=field.get('inline', True)
            )
        await self._send_embed('stats', embed)
    
    async def log_system_message(self, title: str, description: str, color: int = 0x95a5a6):
        """Log general system messages with custom color"""
        embed = Embed(
            title=title,
            description=description[:1000],
            color=color,
            timestamp=datetime.now(timezone.utc)
        )
        await self._send_embed('logs', embed)
    
    async def log_upload_result(self, title: str, success: bool, stats: Dict = None):
        """Log upload result with optional stats"""
        embed = Embed(
            title=f"{'✅' if success else '❌'} Upload {'Success' if success else 'Failed'}",
            description=title[:100],
            color=0x2ecc71 if success else 0xe74c3c,
            timestamp=datetime.now(timezone.utc)
        )
        if stats:
            for key, value in list(stats.items())[:4]:
                embed.add_field(name=key, value=str(value), inline=True)
        await self._send_embed('stats', embed)
    
    # ═══════════════════════════════════════════════════════════════════════════
    # COMMANDS CHANNEL - Main interaction channel
    # ═══════════════════════════════════════════════════════════════════════════
    
    async def log_command(self, user: str, command: str, result: str = ""):
        """Log command execution"""
        embed = Embed(
            title=f"⚡ Command: {command}",
            description=result[:500] if result else "Executed",
            color=0xf39c12,
            timestamp=datetime.now(timezone.utc)
        )
        embed.set_footer(text=f"By {user}")
        await self._send_embed('commands', embed)
    
    async def log_cycle_complete(self, cycle_num: int, shorts_created: int, duration: float):
        """Log cycle completion"""
        embed = Embed(
            title=f"🔄 Cycle #{cycle_num} Complete",
            color=0x3498db,
            timestamp=datetime.now(timezone.utc)
        )
        embed.add_field(name="Shorts Created", value=str(shorts_created), inline=True)
        embed.add_field(name="Duration", value=f"{duration:.0f}s", inline=True)
        await self._send_embed('commands', embed)
    
    # ═══════════════════════════════════════════════════════════════════════════
    # LEGACY COMPATIBILITY
    # ═══════════════════════════════════════════════════════════════════════════
    
    async def send(self, title: str, description: str = "", color: int = 0x00f2ea, **fields):
        """Legacy send method - routes to commands channel"""
        embed = Embed(title=title, description=description, color=color, timestamp=datetime.now(timezone.utc))
        for k, v in list(fields.items())[:6]:
            embed.add_field(name=k, value=str(v)[:100], inline=True)
        await self._send_embed('commands', embed)
    
    async def upload_success(self, title: str, today: int, max_today: int):
        await self.log_upload_result(title, True, {"Today": f"{today}/{max_today}"})
    
    async def upload_failed(self, title: str, error: str):
        await self.log_upload_result(f"{title}\n```{error[:100]}```", False)
    
    async def cycle_complete(self, num: int, created: int, duration: float):
        await self.log_cycle_complete(num, created, duration)
    
    async def crash_report(self, error: str, crashes: int):
        await self.log_error(error, f"Total crashes: {crashes}")
    
    async def system(self, event: str, details: str = ""):
        await self.log_system(event, details, "INFO")
    
    async def sports_report(self, embed_data: Dict):
        """Send sports intelligence report"""
        await self.log_trends(embed_data)
