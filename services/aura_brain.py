"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║   AURA AI BRAIN v2.0 - Gemini 2.5 Flash with Persistent Learning              ║
║   ─────────────────────────────────────────────────────────────────────────── ║
║   🧠 Trend Detection • 📊 Virality Scoring • 🎯 Content Strategy              ║
║   💾 Persistent Memory • 📈 Analytics Learning • 🔄 Continuous Improvement    ║
╚═══════════════════════════════════════════════════════════════════════════════╝
"""

import os
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field, asdict

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


# ═══════════════════════════════════════════════════════════════════════════════
# DATA CLASSES
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class TrendItem:
    """A detected trend with virality scoring"""
    topic: str
    category: str
    virality_score: int
    source: str
    reason: str
    search_terms: List[str] = field(default_factory=list)
    hashtags: List[str] = field(default_factory=list)
    urgency: str = "trending"
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class ContentIdea:
    """A fully formed content idea ready for production"""
    topic: str
    video_title: str
    script: str
    caption: str
    hashtags: List[str]
    emotion_tone: str
    predicted_virality_score: int
    category: str
    hook: str
    discussion_summary: str


@dataclass
class AuraAnalytics:
    """Performance analytics for feedback loop"""
    video_id: str
    title: str = ""
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    watch_time_avg: float = 0.0
    upload_time: str = ""
    category: str = ""
    hashtags: List[str] = field(default_factory=list)
    
    @property
    def engagement_rate(self) -> float:
        if self.views == 0:
            return 0.0
        return ((self.likes + self.comments + self.shares) / self.views) * 100


@dataclass
class LearningEntry:
    """A learning from past performance"""
    timestamp: str
    learning_type: str  # success, failure, insight, pattern
    category: str
    content: str
    metrics: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.5  # 0-1


# ═══════════════════════════════════════════════════════════════════════════════
# PERSISTENT MEMORY
# ═══════════════════════════════════════════════════════════════════════════════

class AuraMemory:
    """
    Persistent memory system for AURA Brain.
    Stores learnings, patterns, and performance data.
    """
    
    def __init__(self, memory_file: Path = None):
        self.memory_file = memory_file or Path("aura_memory.json")
        self.data = {
            "learnings": [],
            "successful_patterns": [],
            "failed_patterns": [],
            "category_performance": {},
            "hashtag_performance": {},
            "time_performance": {},
            "upload_history": [],
            "shadow_banned": [],
            "insights": [],
            "last_updated": None,
            "total_uploads": 0,
            "total_views": 0,
            "total_engagement": 0,
            "version": "2.0"
        }
        self._load()
    
    def _load(self):
        """Load memory from disk"""
        try:
            if self.memory_file.exists():
                with open(self.memory_file, 'r') as f:
                    saved = json.load(f)
                    self.data.update(saved)
                print(f"[AURA Memory] Loaded {len(self.data['learnings'])} learnings, {len(self.data['upload_history'])} uploads")
        except Exception as e:
            print(f"[AURA Memory] Fresh start: {e}")
    
    def save(self):
        """Save memory to disk"""
        try:
            self.data["last_updated"] = datetime.now().isoformat()
            with open(self.memory_file, 'w') as f:
                json.dump(self.data, f, indent=2, default=str)
        except Exception as e:
            print(f"[AURA Memory] Save error: {e}")
    
    def add_learning(self, learning: LearningEntry):
        """Add a new learning"""
        self.data["learnings"].append(asdict(learning))
        self.data["learnings"] = self.data["learnings"][-500:]
        self.save()
    
    def add_upload(self, video_id: str, title: str, category: str, hashtags: List[str]):
        """Record an upload"""
        self.data["upload_history"].append({
            "video_id": video_id,
            "title": title,
            "category": category,
            "hashtags": hashtags,
            "upload_time": datetime.now().isoformat(),
            "views": 0,
            "likes": 0,
            "comments": 0,
            "shares": 0,
            "checked_at": None,
            "shadow_banned": False
        })
        self.data["total_uploads"] += 1
        self.save()
    
    def update_video_stats(self, video_id: str, views: int, likes: int, comments: int, shares: int):
        """Update stats for a video"""
        for upload in self.data["upload_history"]:
            if upload.get("video_id") == video_id:
                upload["views"] = views
                upload["likes"] = likes
                upload["comments"] = comments
                upload["shares"] = shares
                upload["checked_at"] = datetime.now().isoformat()
                
                upload_time = datetime.fromisoformat(upload["upload_time"])
                if views == 0 and datetime.now() - upload_time > timedelta(hours=1):
                    upload["shadow_banned"] = True
                    if video_id not in self.data["shadow_banned"]:
                        self.data["shadow_banned"].append(video_id)
                break
        
        self.data["total_views"] = sum(u.get("views", 0) for u in self.data["upload_history"])
        self.save()
    
    def record_pattern(self, pattern: Dict, success: bool):
        """Record a successful or failed pattern"""
        pattern["timestamp"] = datetime.now().isoformat()
        if success:
            self.data["successful_patterns"].append(pattern)
            self.data["successful_patterns"] = self.data["successful_patterns"][-100:]
        else:
            self.data["failed_patterns"].append(pattern)
            self.data["failed_patterns"] = self.data["failed_patterns"][-100:]
        self.save()
    
    def update_category_stats(self, category: str, views: int, engagement: float):
        """Update category performance"""
        if category not in self.data["category_performance"]:
            self.data["category_performance"][category] = {
                "uploads": 0, "total_views": 0, "avg_engagement": 0
            }
        
        stats = self.data["category_performance"][category]
        stats["uploads"] += 1
        stats["total_views"] += views
        stats["avg_engagement"] = (stats["avg_engagement"] * (stats["uploads"] - 1) + engagement) / stats["uploads"]
        self.save()
    
    def get_best_categories(self, top_n: int = 5) -> List[str]:
        """Get best performing categories"""
        if not self.data["category_performance"]:
            return ["nba", "nfl", "soccer", "mma"]
        
        sorted_cats = sorted(
            self.data["category_performance"].items(),
            key=lambda x: x[1].get("avg_engagement", 0),
            reverse=True
        )
        return [cat for cat, _ in sorted_cats[:top_n]]
    
    def get_context_for_ai(self) -> str:
        """Get memory context for AI prompts"""
        context = []
        
        best_cats = self.get_best_categories()
        if best_cats:
            context.append(f"Best performing categories: {', '.join(best_cats)}")
        
        recent_learnings = self.data["learnings"][-10:]
        if recent_learnings:
            context.append("Recent learnings:")
            for l in recent_learnings:
                context.append(f"  - [{l.get('learning_type', 'insight')}] {l.get('content', '')[:100]}")
        
        if self.data["successful_patterns"]:
            context.append(f"Successful patterns found: {len(self.data['successful_patterns'])}")
        
        if self.data["shadow_banned"]:
            context.append(f"⚠️ {len(self.data['shadow_banned'])} videos may be shadow banned")
        
        context.append(f"Total uploads: {self.data['total_uploads']}, Total views: {self.data['total_views']:,}")
        
        return "\n".join(context)
    
    def get_unchecked_uploads(self, older_than_minutes: int = 60) -> List[Dict]:
        """Get uploads that need analytics check"""
        cutoff = datetime.now() - timedelta(minutes=older_than_minutes)
        unchecked = []
        
        for upload in self.data["upload_history"][-50:]:  # Last 50 only
            try:
                upload_time = datetime.fromisoformat(upload["upload_time"])
                if upload_time < cutoff and not upload.get("checked_at"):
                    unchecked.append(upload)
            except:
                pass
        
        return unchecked


# ═══════════════════════════════════════════════════════════════════════════════
# AURA BRAIN
# ═══════════════════════════════════════════════════════════════════════════════

class AuraBrain:
    """
    AURA's AI Brain powered by Gemini 2.5 Flash
    Now with persistent memory and continuous learning!
    """
    
    STRATEGIST_PROMPT = """You are AURA's AI Brain - a viral content strategist powered by Gemini.

Current date/time: {date}
Target categories: {categories}

YOUR MEMORY AND LEARNINGS:
{memory_context}

Your responsibilities:
1. Detect and score trending topics (0-100 virality)
2. Generate viral content ideas
3. LEARN from past performance
4. Identify patterns in successful content
5. Avoid patterns that led to failures or shadow bans

Use your memory to make BETTER decisions over time."""

    TREND_DETECTION_PROMPT = """Analyze current sports trends and score them for viral potential.

Based on your memory and learnings, identify 5-8 trending topics.
Consider what has worked before and avoid patterns that failed.

Return JSON only:
{
    "trends": [
        {
            "topic": "Specific trending topic",
            "category": "nba|nfl|soccer|mma|baseball|hockey|sports_general",
            "virality_score": 85,
            "reason": "Why this is trending",
            "search_terms": ["term1", "term2"],
            "hashtags": ["tag1", "tag2"],
            "urgency": "breaking|trending|evergreen"
        }
    ],
    "insights": ["Any new patterns or learnings you've noticed"],
    "avoid": ["Topics or patterns to avoid based on memory"]
}"""

    CONTENT_IDEA_PROMPT = """Create a viral content idea for this trend:

Topic: {topic}
Category: {category}
Virality Score: {score}/100
Why Trending: {reason}

LEARNINGS TO APPLY:
{learnings}

Create content that hooks viewers in first 2 seconds, creates emotional response, and encourages engagement.

Return JSON only:
{{
    "video_title": "Engaging title under 100 chars",
    "hook": "First 2 seconds hook",
    "script": "Brief video script/flow",
    "caption": "TikTok caption under 100 chars",
    "hashtags": ["8-10 relevant hashtags"],
    "emotion_tone": "hype|shock|funny|inspiring|dramatic",
    "predicted_virality_score": 85,
    "discussion_summary": "Why this should go viral",
    "learning_applied": "What learning from memory did you apply?"
}}"""

    LEARNING_PROMPT = """Analyze this performance data and extract learnings:

Video: {title}
Category: {category}
Hashtags: {hashtags}
Upload Time: {upload_time}

Performance: Views={views:,} | Likes={likes:,} | Comments={comments} | Shares={shares}
Engagement Rate: {engagement_rate:.2f}%
Our Averages: Views={avg_views:,} | Engagement={avg_engagement:.2f}%

Generate learnings. What worked? What didn't?

Return JSON:
{{
    "success_level": "viral|good|average|poor|shadow_banned",
    "learnings": [
        {{"type": "success|failure|insight|pattern", "content": "What we learned", "confidence": 0.8}}
    ],
    "patterns_identified": ["Any patterns noticed"],
    "recommendations": ["What to do differently"]
}}"""

    def __init__(self, memory_file: Path = None):
        self.api_key = os.getenv('GEMINI_API_KEY')
        self.model = None
        self.memory = AuraMemory(memory_file)
        self.last_trends = []
        self.discord_callback = None
        self._setup()
    
    def _setup(self):
        """Initialize Gemini"""
        if not GEMINI_AVAILABLE or not self.api_key:
            print("[AURA Brain] ⚠️ No API key - running in limited mode")
            return
        
        try:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-2.5-flash')
            print(f"[AURA Brain] ✅ Gemini 2.5 Flash ready | Memory: {len(self.memory.data['learnings'])} learnings")
        except Exception as e:
            print(f"[AURA Brain] ❌ Error: {e}")
    
    @property
    def is_available(self) -> bool:
        return self.model is not None
    
    def set_discord_callback(self, callback):
        """Set callback for logging to Discord"""
        self.discord_callback = callback
    
    async def _log_to_discord(self, title: str, content: str, color: int = 0x9b59b6):
        """Log learning/insight to Discord"""
        if self.discord_callback:
            try:
                await self.discord_callback(title, content, color)
            except:
                pass
    
    def _parse_json(self, text: str) -> dict:
        """Safely parse JSON from Gemini response"""
        try:
            if '```' in text:
                text = text.split('```')[1]
                if text.startswith('json'):
                    text = text[4:]
                text = text.strip()
            return json.loads(text)
        except:
            return {}
    
    def _sync_generate(self, prompt: str) -> str:
        """Synchronous Gemini call"""
        try:
            response = self.model.generate_content(prompt)
            return response.text
        except Exception as e:
            print(f"[AURA Brain] Gemini error: {e}")
            return "{}"
    
    async def detect_trends(self, categories: List[str] = None) -> List[TrendItem]:
        """Detect trends using memory context"""
        if not self.model:
            return []
        
        categories = categories or self.memory.get_best_categories() or ["nba", "nfl", "soccer", "mma"]
        
        try:
            import asyncio
            
            prompt = self.STRATEGIST_PROMPT.format(
                date=datetime.now().strftime("%A, %B %d, %Y %H:%M"),
                categories=", ".join(categories),
                memory_context=self.memory.get_context_for_ai()
            ) + "\n\n" + self.TREND_DETECTION_PROMPT
            
            loop = asyncio.get_event_loop()
            response_text = await loop.run_in_executor(None, self._sync_generate, prompt)
            data = self._parse_json(response_text)
            
            trends = []
            for item in data.get('trends', []):
                trends.append(TrendItem(
                    topic=item.get('topic', ''),
                    category=item.get('category', 'sports'),
                    virality_score=item.get('virality_score', 50),
                    source='gemini_analysis',
                    reason=item.get('reason', ''),
                    search_terms=item.get('search_terms', []),
                    hashtags=item.get('hashtags', []),
                    urgency=item.get('urgency', 'trending')
                ))
            
            for insight in data.get('insights', []):
                self.memory.add_learning(LearningEntry(
                    timestamp=datetime.now().isoformat(),
                    learning_type="insight",
                    category="trends",
                    content=insight,
                    confidence=0.7
                ))
                await self._log_to_discord("🧠 New Insight", insight, 0x9b59b6)
            
            trends.sort(key=lambda x: x.virality_score, reverse=True)
            self.last_trends = trends
            
            return trends
            
        except Exception as e:
            print(f"[AURA Brain] Trend detection error: {e}")
            return []
    
    async def generate_content_idea(self, trend: TrendItem) -> Optional[ContentIdea]:
        """Generate content idea using learnings"""
        if not self.model:
            return None
        
        try:
            import asyncio
            
            recent_learnings = self.memory.data["learnings"][-5:]
            learnings_text = "\n".join([f"- {l.get('content', '')}" for l in recent_learnings])
            
            prompt = self.CONTENT_IDEA_PROMPT.format(
                topic=trend.topic,
                category=trend.category,
                score=trend.virality_score,
                reason=trend.reason,
                learnings=learnings_text or "No specific learnings yet - focus on engagement."
            )
            
            loop = asyncio.get_event_loop()
            response_text = await loop.run_in_executor(None, self._sync_generate, prompt)
            data = self._parse_json(response_text)
            
            if not data:
                return None
            
            if data.get('learning_applied'):
                await self._log_to_discord(
                    "📚 Learning Applied",
                    f"**For:** {trend.topic[:50]}\n**Applied:** {data.get('learning_applied')}",
                    0x3498db
                )
            
            return ContentIdea(
                topic=trend.topic,
                video_title=data.get('video_title', trend.topic),
                script=data.get('script', ''),
                caption=data.get('caption', trend.topic)[:100],
                hashtags=data.get('hashtags', trend.hashtags),
                emotion_tone=data.get('emotion_tone', 'hype'),
                predicted_virality_score=data.get('predicted_virality_score', trend.virality_score),
                category=trend.category,
                hook=data.get('hook', ''),
                discussion_summary=data.get('discussion_summary', '')
            )
            
        except Exception as e:
            print(f"[AURA Brain] Content idea error: {e}")
            return None
    
    async def learn_from_performance(self, analytics: AuraAnalytics) -> Dict:
        """Analyze performance and extract learnings"""
        if not self.model:
            return {}
        
        try:
            import asyncio
            
            total_uploads = self.memory.data["total_uploads"] or 1
            avg_views = self.memory.data["total_views"] / total_uploads
            
            prompt = self.LEARNING_PROMPT.format(
                title=analytics.title,
                category=analytics.category,
                hashtags=", ".join(analytics.hashtags),
                upload_time=analytics.upload_time,
                views=analytics.views,
                likes=analytics.likes,
                comments=analytics.comments,
                shares=analytics.shares,
                engagement_rate=analytics.engagement_rate,
                avg_views=avg_views,
                avg_engagement=2.0
            )
            
            loop = asyncio.get_event_loop()
            response_text = await loop.run_in_executor(None, self._sync_generate, prompt)
            data = self._parse_json(response_text)
            
            for learning in data.get('learnings', []):
                entry = LearningEntry(
                    timestamp=datetime.now().isoformat(),
                    learning_type=learning.get('type', 'insight'),
                    category=analytics.category,
                    content=learning.get('content', ''),
                    metrics={"views": analytics.views, "engagement": analytics.engagement_rate},
                    confidence=learning.get('confidence', 0.5)
                )
                self.memory.add_learning(entry)
                
                emoji = "✅" if learning.get('type') == 'success' else "❌" if learning.get('type') == 'failure' else "💡"
                await self._log_to_discord(
                    f"{emoji} Learning: {analytics.title[:30]}",
                    learning.get('content', ''),
                    0x2ecc71 if learning.get('type') == 'success' else 0xe74c3c
                )
            
            self.memory.update_category_stats(analytics.category, analytics.views, analytics.engagement_rate)
            
            pattern = {
                "category": analytics.category,
                "hashtags": analytics.hashtags,
                "views": analytics.views,
                "engagement": analytics.engagement_rate
            }
            success = data.get('success_level', 'average') in ['viral', 'good']
            self.memory.record_pattern(pattern, success)
            
            return data
            
        except Exception as e:
            print(f"[AURA Brain] Learning error: {e}")
            return {}
    
    async def analyze_shadow_ban(self, video_id: str, title: str) -> bool:
        """Check if a video appears shadow banned"""
        for upload in self.memory.data["upload_history"]:
            if upload.get("video_id") == video_id:
                upload["shadow_banned"] = True
                break
        
        if video_id not in self.memory.data["shadow_banned"]:
            self.memory.data["shadow_banned"].append(video_id)
        
        self.memory.add_learning(LearningEntry(
            timestamp=datetime.now().isoformat(),
            learning_type="failure",
            category="shadow_ban",
            content=f"Video '{title[:50]}' got 0 views in 1+ hours - likely shadow banned",
            confidence=0.8
        ))
        
        self.memory.save()
        
        await self._log_to_discord(
            "🚫 Shadow Ban Detected",
            f"**Video:** {title[:50]}\n**Action:** Marked for deletion",
            0xe74c3c
        )
        
        return True
    
    async def research_mode(self) -> Dict:
        """Research mode - when we can't upload, just learn and analyze"""
        if not self.model:
            return {"status": "limited", "insights": []}
        
        try:
            import asyncio
            
            prompt = f"""AURA Research Mode - No uploads available, focus on learning.

Current Memory:
{self.memory.get_context_for_ai()}

Analyze our performance patterns and generate:
1. Top 3 insights from our data
2. Patterns we should follow
3. Patterns we should avoid
4. Recommendations for next upload session

Return JSON:
{{
    "insights": ["insight1", "insight2", "insight3"],
    "follow_patterns": ["pattern1", "pattern2"],
    "avoid_patterns": ["pattern1", "pattern2"],
    "recommendations": ["rec1", "rec2"],
    "best_time_to_post": "estimate based on data",
    "best_categories": ["cat1", "cat2"]
}}"""
            
            loop = asyncio.get_event_loop()
            response_text = await loop.run_in_executor(None, self._sync_generate, prompt)
            data = self._parse_json(response_text)
            
            for insight in data.get('insights', []):
                self.memory.add_learning(LearningEntry(
                    timestamp=datetime.now().isoformat(),
                    learning_type="insight",
                    category="research",
                    content=insight,
                    confidence=0.6
                ))
            
            await self._log_to_discord(
                "🔬 Research Complete",
                "\n".join([f"• {i}" for i in data.get('insights', [])[:3]]),
                0x9b59b6
            )
            
            return data
            
        except Exception as e:
            print(f"[AURA Brain] Research error: {e}")
            return {}
    
    def record_upload(self, video_id: str, title: str, category: str, hashtags: List[str]):
        """Record a new upload to memory"""
        self.memory.add_upload(video_id, title, category, hashtags)
    
    def get_uploads_needing_check(self) -> List[Dict]:
        """Get uploads that need analytics check"""
        return self.memory.get_unchecked_uploads(older_than_minutes=60)
    
    def get_stats(self) -> Dict:
        """Get brain statistics"""
        return {
            "total_learnings": len(self.memory.data["learnings"]),
            "total_uploads": self.memory.data["total_uploads"],
            "total_views": self.memory.data["total_views"],
            "successful_patterns": len(self.memory.data["successful_patterns"]),
            "failed_patterns": len(self.memory.data["failed_patterns"]),
            "shadow_banned": len(self.memory.data["shadow_banned"]),
            "best_categories": self.memory.get_best_categories()
        }
    
    def format_trends_embed(self) -> Dict:
        """Format trends for Discord embed"""
        if not self.last_trends:
            return {"title": "🔍 No Trends", "description": "No trends detected", "fields": []}
        
        fields = []
        for i, trend in enumerate(self.last_trends[:5]):
            emoji = "🔥" if trend.virality_score >= 80 else "📈" if trend.virality_score >= 60 else "📊"
            fields.append({
                "name": f"{emoji} #{i+1} | {trend.virality_score}/100",
                "value": f"**{trend.topic[:50]}**\n{trend.reason[:100]}",
                "inline": False
            })
        
        return {
            "title": "🔍 AURA Trend Detection",
            "description": f"Found {len(self.last_trends)} trends | Best categories: {', '.join(self.memory.get_best_categories()[:3])}",
            "fields": fields,
            "color": 0x00f2ea,
            "footer": f"Memory: {len(self.memory.data['learnings'])} learnings"
        }
    
    def format_idea_embed(self, idea: ContentIdea) -> Dict:
        """Format content idea for Discord embed"""
        return {
            "title": f"💡 Content Idea | {idea.predicted_virality_score}/100",
            "description": idea.video_title,
            "fields": [
                {"name": "🎣 Hook", "value": idea.hook[:200] or "N/A", "inline": False},
                {"name": "📝 Caption", "value": idea.caption[:100], "inline": True},
                {"name": "😄 Tone", "value": idea.emotion_tone, "inline": True},
                {"name": "#️⃣ Tags", "value": " ".join([f"#{t}" for t in idea.hashtags[:5]]), "inline": False}
            ],
            "color": 0x2ecc71
        }
    
    def format_stats_embed(self) -> Dict:
        """Format brain stats for Discord"""
        stats = self.get_stats()
        return {
            "title": "🧠 AURA Brain Status",
            "fields": [
                {"name": "📚 Learnings", "value": str(stats["total_learnings"]), "inline": True},
                {"name": "📤 Uploads", "value": str(stats["total_uploads"]), "inline": True},
                {"name": "👁️ Total Views", "value": f"{stats['total_views']:,}", "inline": True},
                {"name": "✅ Success Patterns", "value": str(stats["successful_patterns"]), "inline": True},
                {"name": "❌ Failed Patterns", "value": str(stats["failed_patterns"]), "inline": True},
                {"name": "🚫 Shadow Banned", "value": str(stats["shadow_banned"]), "inline": True},
                {"name": "🏆 Best Categories", "value": ", ".join(stats["best_categories"][:3]) or "Learning...", "inline": False}
            ],
            "color": 0x9b59b6
        }
