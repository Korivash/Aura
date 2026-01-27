"""
Viral Content Discovery Service

Discovers trending/viral content from multiple sources:
- Reddit (videos from popular subreddits)
- YouTube Trending (for research/inspiration)
- News/Viral aggregators
- Custom topic searches

This creates a mixed content channel with varied viral content.
"""

import os
import re
import json
import time
import random
import requests
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from urllib.parse import urlparse, parse_qs

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════════════════════

# Content categories - SPORTS FOCUSED
CONTENT_CATEGORIES = {
    "nba": {
        "subreddits": ["nba", "nbahighlights", "basketball", "lakers", "celtics", "heat", "suns", "warriors"],
        "search_terms": ["nba highlight", "basketball dunk", "game winner", "buzzer beater"],
        "hashtags": ["#nba", "#basketball", "#hoops", "#ballislife", "#nbahighlights"]
    },
    "nfl": {
        "subreddits": ["nfl", "football", "fantasyfootball", "cowboys", "eagles", "chiefs", "buffalobills"],
        "search_terms": ["nfl highlight", "touchdown", "incredible catch", "football play"],
        "hashtags": ["#nfl", "#football", "#touchdown", "#nflhighlights", "#sundayfootball"]
    },
    "soccer": {
        "subreddits": ["soccer", "football", "PremierLeague", "LaLiga", "Bundesliga", "MLS", "realmadrid", "Barca"],
        "search_terms": ["soccer goal", "football skill", "amazing goal", "best save"],
        "hashtags": ["#soccer", "#football", "#goal", "#premierleague", "#futbol"]
    },
    "mma": {
        "subreddits": ["mma", "ufc", "boxing", "kickboxing", "martialarts", "bjj"],
        "search_terms": ["ufc knockout", "mma finish", "boxing ko", "incredible knockout"],
        "hashtags": ["#ufc", "#mma", "#knockout", "#boxing", "#fighting"]
    },
    "baseball": {
        "subreddits": ["baseball", "mlb", "homerun", "Dodgers", "Yankees"],
        "search_terms": ["baseball homerun", "mlb highlight", "incredible catch", "pitching"],
        "hashtags": ["#mlb", "#baseball", "#homerun", "#ballpark"]
    },
    "hockey": {
        "subreddits": ["hockey", "nhl", "icehockey", "hockeyfights"],
        "search_terms": ["hockey goal", "nhl highlight", "incredible save", "hockey fight"],
        "hashtags": ["#nhl", "#hockey", "#icehockey", "#hockeyhighlights"]
    },
    "sports_general": {
        "subreddits": ["sports", "theocho", "sportsarefun", "instantbarbarians", "toptalent"],
        "search_terms": ["sports highlight", "incredible play", "game winning", "clutch moment"],
        "hashtags": ["#sports", "#highlights", "#clutch", "#viral", "#sportsmoments"]
    },
    "motorsports": {
        "subreddits": ["formula1", "nascar", "motogp", "indycar", "rally"],
        "search_terms": ["f1 overtake", "nascar crash", "racing highlight", "drift"],
        "hashtags": ["#f1", "#racing", "#motorsports", "#nascar", "#formula1"]
    },
    "golf": {
        "subreddits": ["golf", "progolf"],
        "search_terms": ["golf shot", "hole in one", "amazing putt", "golf highlight"],
        "hashtags": ["#golf", "#pga", "#holeinone", "#golflife"]
    },
    "tennis": {
        "subreddits": ["tennis"],
        "search_terms": ["tennis rally", "amazing shot", "tennis highlight"],
        "hashtags": ["#tennis", "#wimbledon", "#usopen", "#atp"]
    },
    "extreme_sports": {
        "subreddits": ["skateboarding", "snowboarding", "surfing", "bmx", "climbing", "parkour"],
        "search_terms": ["skateboard trick", "snowboard run", "surf barrel", "parkour"],
        "hashtags": ["#extremesports", "#skateboarding", "#surfing", "#bmx", "#parkour"]
    },
    "wrestling": {
        "subreddits": ["wrestling", "SquaredCircle", "WWE", "AEWOfficial", "collegewrestling"],
        "search_terms": ["wrestling highlight", "wwe moment", "wrestling finish"],
        "hashtags": ["#wrestling", "#wwe", "#aew", "#prowrestling"]
    }
}

# User agent for requests
USER_AGENT = "ViralShortsBot/1.0 (Content Discovery)"


# ═══════════════════════════════════════════════════════════════════════════════
# DATA CLASSES
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ViralContent:
    """Represents a piece of viral content discovered"""
    content_id: str
    source: str  # reddit, youtube, tiktok, etc.
    url: str
    title: str
    category: str
    score: int  # upvotes, likes, etc.
    comments: int
    author: str
    created_at: datetime
    duration: Optional[float] = None
    thumbnail_url: Optional[str] = None
    video_url: Optional[str] = None  # Direct video URL if available
    subreddit: Optional[str] = None
    is_video: bool = True
    metadata: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            "content_id": self.content_id,
            "source": self.source,
            "url": self.url,
            "title": self.title,
            "category": self.category,
            "score": self.score,
            "comments": self.comments,
            "author": self.author,
            "created_at": self.created_at.isoformat(),
            "duration": self.duration,
            "thumbnail_url": self.thumbnail_url,
            "video_url": self.video_url,
            "subreddit": self.subreddit,
            "is_video": self.is_video,
            "metadata": self.metadata
        }


# ═══════════════════════════════════════════════════════════════════════════════
# VIRAL DISCOVERY SERVICE
# ═══════════════════════════════════════════════════════════════════════════════

class ViralDiscoveryService:
    """
    Discovers viral content from multiple platforms
    
    Supported sources:
    - Reddit (video posts from popular subreddits)
    - More sources can be added
    """
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT
        })
        
        # Track what we've already seen
        self._seen_ids = set()
        self._load_seen_ids()
    
    def _load_seen_ids(self):
        """Load previously seen content IDs"""
        seen_file = Path("database/seen_viral_ids.json")
        if seen_file.exists():
            try:
                with open(seen_file, 'r') as f:
                    self._seen_ids = set(json.load(f))
            except:
                pass
    
    def _save_seen_ids(self):
        """Save seen content IDs"""
        seen_file = Path("database/seen_viral_ids.json")
        seen_file.parent.mkdir(parents=True, exist_ok=True)
        # Keep only last 10000 IDs
        recent_ids = list(self._seen_ids)[-10000:]
        with open(seen_file, 'w') as f:
            json.dump(recent_ids, f)
    
    def _mark_seen(self, content_id: str):
        """Mark content as seen"""
        self._seen_ids.add(content_id)
    
    def _is_seen(self, content_id: str) -> bool:
        """Check if content was already seen"""
        return content_id in self._seen_ids
    
    # ═══════════════════════════════════════════════════════════════════════════
    # REDDIT DISCOVERY
    # ═══════════════════════════════════════════════════════════════════════════
    
    def discover_reddit(
        self,
        categories: List[str] = None,
        min_score: int = 500,
        max_results: int = 10,
        time_filter: str = "day"  # hour, day, week, month, year, all
    ) -> List[ViralContent]:
        """
        Discover viral videos from Reddit
        
        Args:
            categories: List of categories to search (from CONTENT_CATEGORIES)
            min_score: Minimum upvote score
            max_results: Maximum results to return
            time_filter: Time filter for top posts
            
        Returns:
            List of ViralContent objects
        """
        if categories is None:
            categories = list(CONTENT_CATEGORIES.keys())
        
        results = []
        
        for category in categories:
            if category not in CONTENT_CATEGORIES:
                continue
            
            subreddits = CONTENT_CATEGORIES[category]["subreddits"]
            
            for subreddit in subreddits:
                try:
                    posts = self._fetch_reddit_posts(
                        subreddit=subreddit,
                        sort="top",
                        time_filter=time_filter,
                        limit=25
                    )
                    
                    for post in posts:
                        # Skip if not a video or already seen
                        if not post.get("is_video") and not self._is_reddit_video_link(post):
                            continue
                        
                        if post.get("score", 0) < min_score:
                            continue
                        
                        content_id = f"reddit_{post['id']}"
                        if self._is_seen(content_id):
                            continue
                        
                        # Extract video URL
                        video_url = self._extract_reddit_video_url(post)
                        if not video_url:
                            continue
                        
                        content = ViralContent(
                            content_id=content_id,
                            source="reddit",
                            url=f"https://reddit.com{post.get('permalink', '')}",
                            title=post.get("title", ""),
                            category=category,
                            score=post.get("score", 0),
                            comments=post.get("num_comments", 0),
                            author=post.get("author", "unknown"),
                            created_at=datetime.fromtimestamp(post.get("created_utc", 0)),
                            duration=post.get("media", {}).get("reddit_video", {}).get("duration"),
                            thumbnail_url=post.get("thumbnail"),
                            video_url=video_url,
                            subreddit=subreddit,
                            is_video=True,
                            metadata={
                                "upvote_ratio": post.get("upvote_ratio", 0),
                                "over_18": post.get("over_18", False),
                                "spoiler": post.get("spoiler", False)
                            }
                        )
                        
                        results.append(content)
                        self._mark_seen(content_id)
                        
                        if len(results) >= max_results:
                            break
                    
                    # Rate limiting
                    time.sleep(1)
                    
                except Exception as e:
                    print(f"⚠️ Reddit error for r/{subreddit}: {e}")
                    continue
                
                if len(results) >= max_results:
                    break
            
            if len(results) >= max_results:
                break
        
        self._save_seen_ids()
        return results[:max_results]
    
    def _fetch_reddit_posts(
        self,
        subreddit: str,
        sort: str = "top",
        time_filter: str = "day",
        limit: int = 25
    ) -> List[Dict]:
        """Fetch posts from a subreddit"""
        try:
            url = f"https://www.reddit.com/r/{subreddit}/{sort}.json"
            params = {
                "t": time_filter,
                "limit": limit
            }
            
            response = self.session.get(url, params=params, timeout=10)
            
            # Handle non-200 responses gracefully
            if response.status_code != 200:
                return []
            
            data = response.json()
            
            # Handle None or malformed response
            if not data or not isinstance(data, dict):
                return []
            
            children = data.get("data", {})
            if not children or not isinstance(children, dict):
                return []
            
            posts = [child["data"] for child in children.get("children", []) if child.get("data")]
            
            return posts
        except Exception as e:
            # Silently fail - don't spam logs
            return []
    
    def _is_reddit_video_link(self, post: Dict) -> bool:
        """Check if post contains a video link"""
        url = post.get("url", "")
        
        # Reddit hosted video
        if post.get("is_video"):
            return True
        
        # External video links
        video_domains = ["v.redd.it", "youtube.com", "youtu.be", "streamable.com", 
                        "gfycat.com", "imgur.com", "redgifs.com"]
        
        for domain in video_domains:
            if domain in url:
                return True
        
        # Check for gif
        if url.endswith(".gif") or url.endswith(".gifv"):
            return True
        
        return False
    
    def _extract_reddit_video_url(self, post: Dict) -> Optional[str]:
        """Extract the actual video URL from a Reddit post"""
        # Reddit hosted video
        if post.get("is_video"):
            media = post.get("media", {})
            reddit_video = media.get("reddit_video", {})
            
            # Get the best quality fallback URL
            fallback_url = reddit_video.get("fallback_url")
            if fallback_url:
                return fallback_url
            
            # Or HLS URL
            hls_url = reddit_video.get("hls_url")
            if hls_url:
                return hls_url
        
        # External links
        url = post.get("url", "")
        
        # Streamable
        if "streamable.com" in url:
            return url
        
        # Imgur gifv/mp4
        if "imgur.com" in url:
            if url.endswith(".gifv"):
                return url.replace(".gifv", ".mp4")
            if "/a/" not in url and not url.endswith(".mp4"):
                return url + ".mp4"
            return url
        
        # Gfycat
        if "gfycat.com" in url:
            return url
        
        # Direct video links
        if url.endswith((".mp4", ".webm", ".mov")):
            return url
        
        # v.redd.it links
        if "v.redd.it" in url:
            return url
        
        return None
    
    # ═══════════════════════════════════════════════════════════════════════════
    # MULTI-SOURCE DISCOVERY
    # ═══════════════════════════════════════════════════════════════════════════
    
    def discover_viral(
        self,
        categories: List[str] = None,
        min_score: int = 500,
        max_results: int = 10,
        sources: List[str] = None
    ) -> List[ViralContent]:
        """
        Discover viral content from multiple sources
        
        Args:
            categories: Content categories to search
            min_score: Minimum engagement score
            max_results: Maximum results
            sources: List of sources to use (default: all)
            
        Returns:
            List of ViralContent objects sorted by score
        """
        if sources is None:
            sources = ["reddit"]
        
        all_results = []
        
        # Reddit
        if "reddit" in sources:
            reddit_results = self.discover_reddit(
                categories=categories,
                min_score=min_score,
                max_results=max_results
            )
            all_results.extend(reddit_results)
        
        # Sort by score (engagement)
        all_results.sort(key=lambda x: x.score, reverse=True)
        
        return all_results[:max_results]
    
    def get_random_categories(self, count: int = 3) -> List[str]:
        """Get random categories for varied content"""
        all_categories = list(CONTENT_CATEGORIES.keys())
        return random.sample(all_categories, min(count, len(all_categories)))
    
    def get_category_info(self, category: str) -> Dict:
        """Get info about a category"""
        return CONTENT_CATEGORIES.get(category, {})


# ═══════════════════════════════════════════════════════════════════════════════
# VIRAL VIDEO DOWNLOADER
# ═══════════════════════════════════════════════════════════════════════════════

class ViralVideoDownloader:
    """Downloads videos from viral content sources"""
    
    def __init__(self, output_dir: str = "clips/viral"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def download(self, content: ViralContent) -> Optional[Path]:
        """
        Download a viral video
        
        Args:
            content: ViralContent object
            
        Returns:
            Path to downloaded file or None
        """
        if not content.video_url:
            print(f"⚠️ No video URL for {content.content_id}")
            return None
        
        output_path = self.output_dir / f"{content.content_id}.mp4"
        
        if output_path.exists():
            return output_path
        
        try:
            # Use yt-dlp for most sources (handles Reddit, Streamable, etc.)
            import subprocess
            
            # Find FFmpeg path
            ffmpeg_location = None
            try:
                import imageio_ffmpeg
                ffmpeg_location = imageio_ffmpeg.get_ffmpeg_exe()
            except:
                pass
            
            # Build base command
            cmd = [
                "yt-dlp",
                "-f", "best[ext=mp4]/best",
                "-o", str(output_path),
                "--no-playlist",
                "--max-filesize", "100M",
                "--socket-timeout", "30",
            ]
            
            # Add FFmpeg location if found
            if ffmpeg_location:
                cmd.extend(["--ffmpeg-location", ffmpeg_location])
            
            # For Reddit videos, we need audio merged
            if "v.redd.it" in content.video_url or "reddit" in content.video_url:
                cmd = [
                    "yt-dlp",
                    "-f", "bestvideo+bestaudio/best",
                    "--merge-output-format", "mp4",
                    "-o", str(output_path),
                    "--no-playlist",
                    "--max-filesize", "100M",
                ]
                if ffmpeg_location:
                    cmd.extend(["--ffmpeg-location", ffmpeg_location])
                cmd.append(content.url)  # Use the Reddit post URL
            else:
                cmd.append(content.video_url)
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            
            if output_path.exists():
                print(f"✅ Downloaded viral: {content.title[:50]}...")
                return output_path
            else:
                print(f"⚠️ Download failed: {result.stderr[:200] if result.stderr else 'Unknown error'}")
                return None
                
        except Exception as e:
            print(f"❌ Download error: {e}")
            return None


class TrendSearcher:
    """
    Search Reddit for content related to AI-detected trends.
    Works with AURA Brain to find relevant viral content.
    """
    
    # Map categories to subreddits
    CATEGORY_SUBREDDITS = {
        "nfl": ["nfl", "football", "buffalobills", "chiefs", "eagles"],
        "nba": ["nba", "basketball", "lakers", "celtics"],
        "soccer": ["soccer", "PremierLeague", "realmadrid"],
        "mma": ["mma", "ufc", "boxing"],
        "sports": ["sports", "sportsarefun"],
    }
    
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 KHTML like Gecko Chrome/120.0.0.0 Safari/537.36'
        }
        self.seen_ids = set()
    
    def search_for_trend(
        self,
        trend_topic: str,
        search_terms: List[str] = None,
        category: str = "sports",
        min_score: int = 300,  # Lowered threshold
        max_results: int = 10
    ) -> List[ViralContent]:
        """
        Search Reddit for videos matching a trend topic.
        Uses multiple strategies: search API + subreddit browsing
        """
        results = []
        
        # Build search queries - shorter, simpler queries work better
        queries = self._build_search_queries(trend_topic, search_terms)
        
        print(f"🔍 Searching for trend: {trend_topic[:50]}...")
        print(f"   Queries: {queries[:3]}")
        
        # Strategy 1: Reddit search API
        for query in queries[:3]:
            try:
                posts = self._search_reddit(query, limit=25)
                self._process_posts(posts, results, category, trend_topic, query, min_score, max_results)
                if len(results) >= max_results:
                    break
                time.sleep(0.5)
            except Exception as e:
                continue
        
        # Strategy 2: Browse relevant subreddits if search didn't find enough
        if len(results) < 3:
            subreddits = self.CATEGORY_SUBREDDITS.get(category, ["sports"])
            for sub in subreddits[:3]:
                try:
                    posts = self._fetch_subreddit_top(sub)
                    self._process_posts(posts, results, category, trend_topic, f"r/{sub}", min_score, max_results)
                    if len(results) >= max_results:
                        break
                    time.sleep(0.5)
                except:
                    continue
        
        # Sort by score
        results.sort(key=lambda x: x.score, reverse=True)
        print(f"📋 Found {len(results)} videos for trend")
        
        return results[:max_results]
    
    def _process_posts(self, posts: List[Dict], results: List, category: str, 
                       trend_topic: str, query: str, min_score: int, max_results: int):
        """Process posts and add valid ones to results"""
        for post in posts:
            if len(results) >= max_results:
                break
            
            # Skip non-videos
            if not post.get("is_video") and not self._has_video(post):
                continue
            
            if post.get("score", 0) < min_score:
                continue
            
            content_id = f"trend_{post.get('id', '')}"
            if content_id in self.seen_ids or not post.get('id'):
                continue
            
            video_url = self._extract_video_url(post)
            if not video_url:
                continue
            
            try:
                content = ViralContent(
                    content_id=content_id,
                    source="reddit_trend",
                    url=f"https://reddit.com{post.get('permalink', '')}",
                    title=post.get("title", ""),
                    category=category,
                    score=post.get("score", 0),
                    comments=post.get("num_comments", 0),
                    author=post.get("author", "unknown"),
                    created_at=datetime.fromtimestamp(post.get("created_utc", time.time())),
                    video_url=video_url,
                    subreddit=post.get("subreddit", ""),
                    is_video=True,
                    metadata={
                        "trend_topic": trend_topic,
                        "search_query": query,
                        "upvote_ratio": post.get("upvote_ratio", 0)
                    }
                )
                results.append(content)
                self.seen_ids.add(content_id)
            except:
                continue
    
    def _build_search_queries(self, topic: str, extra_terms: List[str] = None) -> List[str]:
        """Build search queries - shorter is better for Reddit search"""
        queries = []
        
        # Clean topic - remove special chars
        clean_topic = re.sub(r'[^\w\s]', '', topic).strip()
        words = clean_topic.split()
        
        # Extract key terms (1-3 words work best)
        # Prioritize capitalized words (names, teams)
        caps = [w for w in words if len(w) > 1 and w[0].isupper()]
        if caps:
            queries.append(' '.join(caps[:2]))  # First 2 capitalized words
        
        # First 2 words of topic
        if len(words) >= 2:
            queries.append(' '.join(words[:2]))
        
        # Add provided search terms (they're usually good)
        if extra_terms:
            for term in extra_terms[:3]:
                # Take first 2-3 words of each term
                term_words = term.split()[:3]
                queries.append(' '.join(term_words))
        
        # Deduplicate while preserving order
        seen = set()
        unique = []
        for q in queries:
            q_lower = q.lower()
            if q_lower not in seen and len(q) > 3:
                seen.add(q_lower)
                unique.append(q)
        
        return unique[:5]
    
    def _search_reddit(self, query: str, limit: int = 25) -> List[Dict]:
        """Search Reddit for posts - simplified query"""
        try:
            url = "https://www.reddit.com/search.json"
            params = {
                "q": query,  # Simple query, no modifiers
                "sort": "top",
                "t": "week",
                "limit": limit,
                "type": "link"
            }
            
            response = requests.get(url, headers=self.headers, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data and isinstance(data, dict):
                    children = data.get("data", {}).get("children", [])
                    return [post["data"] for post in children if post.get("data")]
            
        except Exception:
            pass
        
        return []
    
    def _fetch_subreddit_top(self, subreddit: str, limit: int = 25) -> List[Dict]:
        """Fetch top posts from a subreddit"""
        try:
            url = f"https://www.reddit.com/r/{subreddit}/top.json"
            params = {"t": "day", "limit": limit}
            
            response = requests.get(url, headers=self.headers, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data and isinstance(data, dict):
                    children = data.get("data", {}).get("children", [])
                    return [post["data"] for post in children if post.get("data")]
        except:
            pass
        return []
    
    def _has_video(self, post: Dict) -> bool:
        """Check if post has video content"""
        if post.get("is_video"):
            return True
        url = post.get("url", "")
        return any(x in url for x in ["v.redd.it", "streamable", "gfycat", "imgur.com/a/", ".mp4", ".gif"])
    
    def _extract_video_url(self, post: Dict) -> Optional[str]:
        """Extract video URL from post"""
        try:
            # Reddit native video
            if post.get("is_video"):
                media = post.get("media") or {}
                reddit_video = media.get("reddit_video") or {}
                if reddit_video:
                    return reddit_video.get("fallback_url") or reddit_video.get("hls_url")
            
            # External video links
            url = post.get("url", "")
            if any(x in url for x in ["v.redd.it", "streamable", "gfycat", ".mp4"]):
                return url
            
            # Crosspost
            crosspost = post.get("crosspost_parent_list")
            if crosspost and len(crosspost) > 0:
                return self._extract_video_url(crosspost[0])
        except:
            pass
        
        return None


# ═══════════════════════════════════════════════════════════════════════════════
# TEST
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("🔍 Testing Viral Discovery Service...")
    
    discovery = ViralDiscoveryService()
    
    # Test Reddit discovery
    print("\n📱 Discovering Reddit videos...")
    results = discovery.discover_reddit(
        categories=["fitness", "funny", "gaming"],
        min_score=1000,
        max_results=5
    )
    
    print(f"\n📋 Found {len(results)} viral videos:")
    for r in results:
        print(f"  • [{r.category}] {r.title[:50]}... ({r.score:,} upvotes)")
        print(f"    Source: r/{r.subreddit} | URL: {r.video_url[:50]}...")
    
    # Test download
    if results:
        print("\n⬇️ Testing download...")
        downloader = ViralVideoDownloader()
        path = downloader.download(results[0])
        if path:
            print(f"✅ Downloaded to: {path}")
