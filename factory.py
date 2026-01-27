"""
Twitch Shorts Factory - Main Orchestrator

Automated pipeline for converting Twitch clips AND viral content into YouTube Shorts
"""

import sys
import time
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Any

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from config import config
from database import ClipsDatabase, ClipRecord
from services import (
    TwitchClient,
    TwitchClip,
    TwitchAPIError,
    ClipDownloader,
    DownloadError,
    GeminiAnalyzer,
    AIAnalysisResult,
    VideoProcessor,
    VideoProcessingError
)
from utils import FactoryLogger

# Viral content discovery (optional)
try:
    from services.viral_discovery import (
        ViralDiscoveryService,
        ViralVideoDownloader,
        ViralContent,
        CONTENT_CATEGORIES
    )
    VIRAL_AVAILABLE = True
except ImportError:
    VIRAL_AVAILABLE = False


class ShortsFactory:
    """
    Main orchestrator for the Twitch Shorts Factory
    
    Handles the complete pipeline:
    1. Discover viral clips from Twitch AND other sources (Reddit, etc.)
    2. Download clips
    3. Analyze with AI
    4. Process into Shorts
    5. Track in database
    """
    
    def __init__(self, base_dir: Path = None):
        """Initialize the factory with all components"""
        if base_dir:
            self.config = config
            self.config.paths = config.paths.__class__.from_env(base_dir)
        else:
            self.config = config
        
        # Validate configuration
        errors = self.config.validate()
        if errors:
            raise ValueError(f"Configuration errors: {', '.join(errors)}")
        
        # Initialize logger
        self.logger = FactoryLogger(self.config.paths.logs)
        
        # Initialize database
        self.db = ClipsDatabase(self.config.paths.database)
        
        # Initialize services
        self.twitch = TwitchClient(
            self.config.twitch.client_id,
            self.config.twitch.client_secret
        )
        
        self.downloader = ClipDownloader(self.config.paths.raw_clips)
        
        self.ai = GeminiAnalyzer(
            self.config.gemini.api_key,
            self.config.gemini.model
        )
        
        self.processor = VideoProcessor(self.config.paths.shorts)
        
        # Initialize viral discovery (if available)
        if VIRAL_AVAILABLE:
            self.viral_discovery = ViralDiscoveryService()
            self.viral_downloader = ViralVideoDownloader(str(self.config.paths.raw_clips / "viral"))
            print("✅ Viral content discovery enabled")
        else:
            self.viral_discovery = None
            self.viral_downloader = None
        
        # Cache of processed IDs for quick lookup
        self._processed_ids = self.db.get_processed_clip_ids()
    
    def discover_clips(
        self,
        game_ids: List[str] = None,
        min_views: int = 1000,
        hours_back: int = 24,
        limit: int = None
    ) -> List[TwitchClip]:
        """
        Discover viral clips from Twitch
        """
        if game_ids is None:
            game_ids = self.config.processing.default_game_ids
        
        if limit is None:
            limit = self.config.processing.max_clips_per_run
        
        self.logger.info(f"🔍 Discovering clips (min {min_views:,} views, last {hours_back}h)")
        
        new_clips = []
        
        for clip in self.twitch.get_trending_clips(
            game_ids=game_ids,
            min_views=min_views,
            hours_back=hours_back,
            limit=limit * 2
        ):
            if clip.id in self._processed_ids:
                self.logger.clip_skipped(clip.id, "already in database")
                continue
            
            if clip.duration < self.config.processing.min_duration:
                self.logger.clip_skipped(clip.id, f"too short ({clip.duration:.1f}s)")
                continue
            
            self.logger.clip_discovered(clip.id, clip.broadcaster_name, clip.view_count)
            new_clips.append(clip)
            
            if len(new_clips) >= limit:
                break
        
        self.logger.info(f"📋 Found {len(new_clips)} new clips to process")
        return new_clips
    
    def discover_clips_from_streamers(
        self,
        streamer_names: List[str],
        min_views: int = 1000,
        hours_back: int = 24,
        limit: int = 10
    ) -> List[TwitchClip]:
        """
        Discover clips from specific streamers
        
        Args:
            streamer_names: List of Twitch usernames
            min_views: Minimum view count
            hours_back: Hours to look back
            limit: Maximum clips to return
            
        Returns:
            List of TwitchClip objects
        """
        from datetime import datetime, timedelta
        
        self.logger.info(f"🔍 Discovering clips from streamers: {', '.join(streamer_names[:5])}")
        
        start_date = datetime.utcnow() - timedelta(hours=hours_back)
        all_clips = []
        
        for streamer_name in streamer_names:
            try:
                # Get user ID from username
                user = self.twitch.get_user_by_login(streamer_name)
                if not user:
                    self.logger.warning(f"Streamer not found: {streamer_name}")
                    continue
                
                broadcaster_id = user['id']
                self.logger.info(f"📺 Fetching clips from {streamer_name} (ID: {broadcaster_id})")
                
                # Get clips from this streamer
                clips, _ = self.twitch.get_clips_by_broadcaster(
                    broadcaster_id=broadcaster_id,
                    first=20,
                    started_at=start_date
                )
                
                # Filter by view count and already processed
                for clip in clips:
                    if clip.view_count >= min_views and clip.id not in self._processed_ids:
                        if clip.duration >= self.config.processing.min_duration:
                            all_clips.append(clip)
                            self.logger.clip_discovered(clip.id, clip.broadcaster_name, clip.view_count)
                
            except Exception as e:
                self.logger.warning(f"Error fetching clips from {streamer_name}: {e}")
                continue
        
        # Sort by views and limit
        all_clips.sort(key=lambda c: c.view_count, reverse=True)
        new_clips = all_clips[:limit]
        
        self.logger.info(f"📋 Found {len(new_clips)} clips from specified streamers")
        return new_clips
    
    def discover_viral(
        self,
        categories: List[str] = None,
        min_score: int = 500,
        limit: int = 5
    ) -> List[ViralContent]:
        """
        Discover viral content from Reddit and other sources
        
        Args:
            categories: Content categories (fitness, funny, gaming, etc.)
            min_score: Minimum engagement score (upvotes)
            limit: Maximum results
            
        Returns:
            List of ViralContent objects
        """
        if not VIRAL_AVAILABLE or not self.viral_discovery:
            self.logger.warning("Viral discovery not available")
            return []
        
        if categories is None:
            # Get random mix of categories for variety
            categories = self.viral_discovery.get_random_categories(4)
        
        self.logger.info(f"🌐 Discovering viral content from: {', '.join(categories)}")
        
        results = self.viral_discovery.discover_viral(
            categories=categories,
            min_score=min_score,
            max_results=limit
        )
        
        # Filter already processed
        new_results = []
        for content in results:
            if content.content_id in self._processed_ids:
                continue
            new_results.append(content)
            self.logger.info(f"📡 Found viral: [{content.category}] {content.title[:50]}... ({content.score:,} upvotes)")
        
        self.logger.info(f"📋 Found {len(new_results)} new viral videos to process")
        return new_results
    
    def _viral_to_record(self, content: ViralContent) -> ClipRecord:
        """Convert ViralContent to ClipRecord"""
        return ClipRecord(
            clip_id=content.content_id,
            streamer=content.author,
            streamer_id=content.source,
            title=content.title,
            clip_url=content.url,
            video_url=content.video_url,
            thumbnail_url=content.thumbnail_url,
            view_count=content.score,  # Use score as proxy
            duration=content.duration or 60,
            game_id=content.category,
            game_name=content.category.title(),
            created_at=content.created_at.isoformat(),
            discovered_at=datetime.now().isoformat(),
            status="discovered",
            ai_analysis={
                "source": content.source,
                "subreddit": content.subreddit,
                "comments": content.comments,
                "category": content.category,
                "hashtags": CONTENT_CATEGORIES.get(content.category, {}).get("hashtags", [])
            }
        )
    
    def download_viral(self, content: ViralContent) -> Optional[Path]:
        """Download a viral video"""
        if not self.viral_downloader:
            return None
        
        self.logger.info(f"⬇️ Downloading viral: {content.title[:50]}...")
        
        try:
            file_path = self.viral_downloader.download(content)
            
            if file_path and file_path.exists():
                size_mb = file_path.stat().st_size / (1024 * 1024)
                self.logger.info(f"✅ Downloaded viral ({size_mb:.1f} MB)")
                
                record = self._viral_to_record(content)
                record.raw_file_path = str(file_path)
                record.status = "downloaded"
                self.db.upsert_clip(record)
                self._processed_ids.add(content.content_id)
                
                return file_path
            else:
                self.logger.error(f"Failed to download viral: {content.content_id}")
                return None
                
        except Exception as e:
            self.logger.error(f"Viral download error: {e}")
            return None
    
    def process_viral_content(
        self,
        content: ViralContent,
        file_path: Path,
        convert_to_vertical: bool = True,
        add_title_overlay: bool = False
    ) -> Optional[Dict]:
        """
        Process a viral video through the pipeline
        
        Args:
            content: ViralContent object
            file_path: Path to downloaded video
            convert_to_vertical: Convert to 9:16
            add_title_overlay: Add text overlay
            
        Returns:
            Result dictionary or None
        """
        try:
            # Get video duration
            video_info = self.processor.get_video_info(file_path)
            duration = video_info.get("duration", 60)
            
            # Analyze with AI
            self.logger.info(f"🤖 Analyzing viral content with Gemini AI...")
            
            category_info = CONTENT_CATEGORIES.get(content.category, {})
            
            analysis = self.ai.analyze_clip(
                clip_id=content.content_id,
                clip_title=content.title,
                streamer_name=f"r/{content.subreddit}" if content.subreddit else content.author,
                game_name=content.category.title(),
                duration=duration,
                view_count=content.score
            )
            
            self.logger.info(f"🧠 AI generated {len(analysis.titles)} title options")
            
            # Process video using create_short method
            self.logger.info(f"🎬 Processing viral video...")
            
            title_overlay = None
            if add_title_overlay and analysis.titles:
                title_overlay = analysis.titles[0][:50]
            
            short_path, thumb_path, short_duration = self.processor.create_short(
                input_path=file_path,
                clip_id=content.content_id,
                start_time=analysis.highlight_start,
                end_time=min(analysis.highlight_end, duration),
                convert_vertical=convert_to_vertical,
                title_overlay=title_overlay,
                extract_thumbnail=True,
                thumbnail_timestamp=min(duration, analysis.highlight_end - analysis.highlight_start) / 3
            )
            
            # Update database
            record = self.db.get_clip(content.content_id)
            if record:
                record.short_file_path = str(short_path) if short_path else None
                record.thumbnail_file_path = str(thumb_path) if thumb_path else None
                record.status = "processed"
                record.ai_analysis = record.ai_analysis or {}
                record.ai_analysis.update({
                    "titles": analysis.titles,
                    "video_bio": analysis.video_bio,
                    "tags": analysis.tags + category_info.get("hashtags", []),
                    "virality_score": analysis.virality_score,
                    "thumbnail_description": analysis.thumbnail_description,
                    "source": content.source,
                    "category": content.category
                })
                self.db.update_clip(record)
            
            result = {
                "content_id": content.content_id,
                "clip_id": content.content_id,  # For compatibility
                "source": content.source,
                "category": content.category,
                "original_title": content.title,
                "ai_titles": analysis.titles,
                "virality_score": analysis.virality_score,
                "short_path": str(short_path),
                "thumbnail_path": str(thumb_path) if thumb_path else None,
                "duration": short_duration
            }
            
            self.logger.info(f"🎥 Created Short from viral: {content.title[:40]}... ({short_duration:.1f}s)")
            return result
            
        except Exception as e:
            self.logger.error(f"❌ Failed to process viral content: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _clip_to_record(self, clip: TwitchClip) -> ClipRecord:
        """Convert TwitchClip to ClipRecord"""
        game_name = "Unknown"
        if clip.game_id:
            try:
                game_info = self.twitch.get_game_info(game_id=clip.game_id)
                if game_info:
                    game_name = game_info.get("name", "Unknown")
            except:
                pass
        
        return ClipRecord(
            clip_id=clip.id,
            streamer=clip.broadcaster_name,
            streamer_id=clip.broadcaster_id,
            title=clip.title,
            clip_url=clip.url,
            video_url=clip.get_download_url(),
            thumbnail_url=clip.thumbnail_url,
            view_count=clip.view_count,
            duration=clip.duration,
            game_id=clip.game_id,
            game_name=game_name,
            created_at=clip.created_at,
            discovered_at=datetime.now().isoformat(),
            status="discovered"
        )
    
    def download_clip(self, clip: TwitchClip) -> Optional[Path]:
        """Download a single clip"""
        self.logger.clip_downloading(clip.id, clip.url)
        
        try:
            file_path, size_mb = self.downloader.download_clip(
                clip_url=clip.url,
                download_url=clip.get_download_url(),
                clip_id=clip.id,
                prefer_ytdlp=True  # Use yt-dlp as primary (most reliable for Twitch)
            )
            
            if not self.downloader.validate_download(file_path):
                raise DownloadError("Downloaded file validation failed")
            
            self.logger.clip_downloaded(clip.id, file_path, size_mb)
            
            record = self._clip_to_record(clip)
            record.raw_file_path = str(file_path)
            record.status = "downloaded"
            self.db.upsert_clip(record)
            self._processed_ids.add(clip.id)
            
            return file_path
            
        except DownloadError as e:
            self.logger.error(str(e), clip.id)
            self.downloader.cleanup_failed_download(clip.id)
            
            record = self._clip_to_record(clip)
            record.status = "failed"
            record.error_message = str(e)
            self.db.upsert_clip(record)
            
            return None
    
    def analyze_clip(
        self,
        clip_id: str,
        video_path: Path,
        use_video_analysis: bool = False
    ) -> Optional[AIAnalysisResult]:
        """Analyze a clip with AI"""
        record = self.db.get_clip(clip_id)
        if not record:
            self.logger.error(f"Clip {clip_id} not found in database")
            return None
        
        self.logger.ai_analysis_start(clip_id)
        
        try:
            if use_video_analysis:
                result = self.ai.analyze_clip_with_video(
                    clip_id=clip_id,
                    video_path=video_path,
                    clip_title=record.title,
                    streamer_name=record.streamer,
                    game_name=record.game_name,
                    duration=record.duration,
                    view_count=record.view_count
                )
            else:
                result = self.ai.analyze_clip(
                    clip_id=clip_id,
                    clip_title=record.title,
                    streamer_name=record.streamer,
                    game_name=record.game_name,
                    duration=record.duration,
                    view_count=record.view_count
                )
            
            self.logger.ai_analysis_complete(clip_id, len(result.titles))
            
            record.ai_analysis = result.to_dict()
            self.db.update_clip(record)
            
            return result
            
        except Exception as e:
            self.logger.error(f"AI analysis failed: {e}", clip_id)
            return None
    
    def process_clip(
        self,
        clip_id: str,
        video_path: Path,
        ai_result: AIAnalysisResult,
        convert_vertical: bool = True,
        add_title_overlay: bool = False
    ) -> Optional[Path]:
        """Process a clip into a YouTube Short"""
        self.logger.clip_processing(clip_id)
        
        try:
            title_overlay = None
            if add_title_overlay and ai_result.titles:
                title_overlay = ai_result.titles[0][:50]
            
            # Calculate expected duration for thumbnail timestamp
            expected_duration = ai_result.highlight_end - ai_result.highlight_start
            
            short_path, thumbnail_path, duration = self.processor.create_short(
                input_path=video_path,
                clip_id=clip_id,
                start_time=ai_result.highlight_start,
                end_time=ai_result.highlight_end,
                convert_vertical=convert_vertical,
                title_overlay=title_overlay,
                extract_thumbnail=True,
                thumbnail_timestamp=expected_duration / 3
            )
            
            self.logger.clip_processed(clip_id, short_path, duration)
            
            self.db.mark_clip_processed(
                clip_id=clip_id,
                short_file_path=str(short_path),
                thumbnail_file_path=str(thumbnail_path) if thumbnail_path else None,
                ai_analysis=ai_result.to_dict()
            )
            
            return short_path
            
        except VideoProcessingError as e:
            self.logger.error(f"Processing failed: {e}", clip_id)
            self.db.mark_clip_failed(clip_id, str(e))
            return None
    
    def process_single_clip(
        self,
        clip: TwitchClip,
        use_video_analysis: bool = False,
        convert_vertical: bool = True,
        add_title_overlay: bool = False
    ) -> Optional[Dict[str, Any]]:
        """Full pipeline for a single clip"""
        # Step 1: Download
        video_path = self.download_clip(clip)
        if not video_path:
            return None
        
        # Step 2: Analyze
        ai_result = self.analyze_clip(clip.id, video_path, use_video_analysis)
        if not ai_result:
            ai_result = AIAnalysisResult(
                clip_id=clip.id,
                highlight_start=0,
                highlight_end=min(clip.duration, 60),
                titles=[clip.title],
                video_bio=f"Epic moment from {clip.broadcaster_name}!",
                thumbnail_description="Gaming moment",
                tags=["gaming", "shorts", "viral"],
                caption_suggestions=[],
                virality_score=5,
                content_warnings=[],
                raw_response=""
            )
        
        # Step 3: Process
        short_path = self.process_clip(
            clip.id,
            video_path,
            ai_result,
            convert_vertical,
            add_title_overlay
        )
        if not short_path:
            return None
        
        return {
            "clip_id": clip.id,
            "streamer": clip.broadcaster_name,
            "original_title": clip.title,
            "ai_titles": ai_result.titles,
            "video_bio": ai_result.video_bio,
            "tags": ai_result.tags,
            "virality_score": ai_result.virality_score,
            "short_path": str(short_path),
            "duration": ai_result.highlight_end - ai_result.highlight_start
        }
    
    def run(
        self,
        game_ids: List[str] = None,
        streamer_names: List[str] = None,
        min_views: int = 1000,
        hours_back: int = 24,
        max_clips: int = None,
        use_video_analysis: bool = False,
        convert_vertical: bool = True,
        add_title_overlay: bool = False,
        include_viral: bool = True,
        viral_categories: List[str] = None,
        viral_ratio: float = 0.4,  # 40% viral, 60% Twitch
        extra_viral_content: List = None  # Pre-discovered trend content
    ) -> List[Dict[str, Any]]:
        """
        Run the full factory pipeline
        
        Args:
            game_ids: Twitch game IDs to search
            streamer_names: Specific Twitch streamers to get clips from
            min_views: Minimum views for clips
            hours_back: Hours to look back
            max_clips: Maximum clips to process
            use_video_analysis: Use AI video analysis
            convert_vertical: Convert to 9:16
            add_title_overlay: Add text overlay
            include_viral: Include viral content from Reddit etc.
            viral_categories: Categories for viral content
            viral_ratio: Ratio of viral to Twitch content
            extra_viral_content: Pre-discovered content from trend searches
            
        Returns:
            List of processed results
        """
        start_time = time.time()
        self.logger.run_started()
        self.logger.reset_stats()
        
        results = []
        
        try:
            # Calculate split
            total_clips = max_clips or self.config.processing.max_clips_per_run
            viral_count = int(total_clips * viral_ratio) if include_viral and VIRAL_AVAILABLE else 0
            twitch_count = total_clips - viral_count
            
            # ═══════════════════════════════════════════════════════════════
            # TWITCH CLIPS
            # ═══════════════════════════════════════════════════════════════
            if twitch_count > 0:
                self.logger.info(f"📺 Processing {twitch_count} Twitch clips...")
                
                # If specific streamers are provided, get clips from them
                if streamer_names:
                    clips = self.discover_clips_from_streamers(
                        streamer_names=streamer_names,
                        min_views=min_views,
                        hours_back=hours_back,
                        limit=twitch_count
                    )
                else:
                    clips = self.discover_clips(
                        game_ids=game_ids,
                        min_views=min_views,
                        hours_back=hours_back,
                        limit=twitch_count
                    )
                
                for clip in clips:
                    result = self.process_single_clip(
                        clip,
                        use_video_analysis=use_video_analysis,
                        convert_vertical=convert_vertical,
                        add_title_overlay=add_title_overlay
                    )
                    
                    if result:
                        result["source"] = "twitch"
                        results.append(result)
                    
                    time.sleep(1)
            
            # ═══════════════════════════════════════════════════════════════
            # VIRAL CONTENT (Reddit, etc.)
            # ═══════════════════════════════════════════════════════════════
            if viral_count > 0 and VIRAL_AVAILABLE:
                self.logger.info(f"🌐 Processing {viral_count} viral videos...")
                
                viral_contents = self.discover_viral(
                    categories=viral_categories,
                    min_score=500,
                    limit=viral_count
                )
                
                # Add pre-discovered trend content if provided
                if extra_viral_content:
                    self.logger.info(f"🔥 Adding {len(extra_viral_content)} trend-matched videos")
                    viral_contents = extra_viral_content + viral_contents
                    # Limit to prevent overload
                    viral_contents = viral_contents[:viral_count + len(extra_viral_content)]
                
                for content in viral_contents:
                    # Download
                    file_path = self.download_viral(content)
                    if not file_path:
                        continue
                    
                    # Process
                    result = self.process_viral_content(
                        content=content,
                        file_path=file_path,
                        convert_to_vertical=convert_vertical,
                        add_title_overlay=add_title_overlay
                    )
                    
                    if result:
                        result["source"] = content.source
                        results.append(result)
                    
                    time.sleep(1)
            
        except Exception as e:
            self.logger.error(f"Factory run failed: {e}")
        
        finally:
            duration = time.time() - start_time
            self.logger.run_completed(duration)
            
            # Summary
            twitch_results = [r for r in results if r.get("source") == "twitch"]
            viral_results = [r for r in results if r.get("source") != "twitch"]
            self.logger.info(f"📊 Results: {len(twitch_results)} Twitch + {len(viral_results)} Viral = {len(results)} total")
        
        return results
    
    def get_stats(self) -> Dict[str, Any]:
        """Get factory statistics"""
        db_stats = self.db.get_stats()
        return {
            **db_stats,
            "config": {
                "max_duration": self.config.processing.max_duration,
                "min_duration": self.config.processing.min_duration,
                "scan_interval": self.config.processing.scan_interval,
                "default_games": self.config.processing.default_game_ids
            }
        }
    
    def retry_failed_clips(self, max_retries: int = 3) -> List[Dict[str, Any]]:
        """Retry processing failed clips"""
        failed_clips = self.db.get_failed_clips(max_retries)
        self.logger.info(f"🔄 Retrying {len(failed_clips)} failed clips")
        
        results = []
        
        for record in failed_clips:
            clip = type('Clip', (), {
                'id': record.clip_id,
                'url': record.clip_url,
                'broadcaster_name': record.streamer,
                'broadcaster_id': record.streamer_id,
                'title': record.title,
                'view_count': record.view_count,
                'duration': record.duration,
                'game_id': record.game_id,
                'get_download_url': lambda r=record: r.video_url
            })()
            
            result = self.process_single_clip(clip)
            if result:
                results.append(result)
        
        return results


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Twitch Shorts Factory - Automated viral clip processing"
    )
    parser.add_argument("--min-views", type=int, default=1000,
                       help="Minimum view count for clips (default: 1000)")
    parser.add_argument("--hours", type=int, default=24,
                       help="Hours to look back for clips (default: 24)")
    parser.add_argument("--max-clips", type=int, default=10,
                       help="Maximum clips to process (default: 10)")
    parser.add_argument("--games", type=str, default=None,
                       help="Comma-separated game IDs to search")
    parser.add_argument("--no-vertical", action="store_true",
                       help="Don't convert to vertical format")
    parser.add_argument("--add-title", action="store_true",
                       help="Add title overlay to videos")
    parser.add_argument("--video-analysis", action="store_true",
                       help="Use video in AI analysis (slower but more accurate)")
    parser.add_argument("--retry-failed", action="store_true",
                       help="Retry previously failed clips")
    parser.add_argument("--stats", action="store_true",
                       help="Show factory statistics")
    
    args = parser.parse_args()
    
    factory = ShortsFactory()
    
    if args.stats:
        stats = factory.get_stats()
        print("\n📊 Factory Statistics:")
        print(f"   Total Clips: {stats['total_clips']}")
        print(f"   Total Shorts: {stats['total_shorts']}")
        print(f"   Last Updated: {stats['last_updated']}")
        print(f"   Status Breakdown: {stats['status_breakdown']}")
        return
    
    if args.retry_failed:
        results = factory.retry_failed_clips()
        print(f"\n✅ Successfully retried {len(results)} clips")
        return
    
    game_ids = None
    if args.games:
        game_ids = [g.strip() for g in args.games.split(",")]
    
    results = factory.run(
        game_ids=game_ids,
        min_views=args.min_views,
        hours_back=args.hours,
        max_clips=args.max_clips,
        use_video_analysis=args.video_analysis,
        convert_vertical=not args.no_vertical,
        add_title_overlay=args.add_title
    )
    
    print(f"\n🎬 Created {len(results)} Shorts:")
    for result in results:
        print(f"   • {result['clip_id']}: {result['ai_titles'][0][:50]}...")
        print(f"     Score: {result['virality_score']}/10 | {result['duration']:.1f}s")


if __name__ == "__main__":
    main()
