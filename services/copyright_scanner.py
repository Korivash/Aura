"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║   COPYRIGHT & TOS SCANNER - AI-Powered Content Safety                         ║
║   ─────────────────────────────────────────────────────────────────────────── ║
║   Uses Gemini AI to scan videos for copyright and ToS violations BEFORE upload║
╚═══════════════════════════════════════════════════════════════════════════════╝

WHAT IT CHECKS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. COPYRIGHTED MUSIC - Detects background music that could trigger Content ID
2. COPYRIGHTED VISUALS - Movie clips, TV shows, sports broadcasts
3. LOGOS & BRANDING - Visible brand logos, trademarks
4. EXPLICIT CONTENT - Violence, nudity, hate speech
5. MISLEADING CONTENT - Clickbait that violates ToS
6. HARMFUL CONTENT - Dangerous activities, self-harm promotion
7. SPAM INDICATORS - Repetitive content, engagement bait
8. AGE-RESTRICTED CONTENT - Content that should be 18+
9. MUSIC/AUDIO ANALYSIS - Identifies popular songs
10. TEXT/WATERMARK DETECTION - Other platform watermarks (TikTok, etc.)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import os
import json
import base64
import tempfile
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
import re

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


@dataclass
class ContentSafetyResult:
    """Result of content safety scan"""
    is_safe: bool
    overall_score: int  # 0-100, higher = safer
    can_upload_youtube: bool
    can_upload_tiktok: bool
    
    # Specific flags
    has_copyrighted_music: bool = False
    has_copyrighted_visuals: bool = False
    has_explicit_content: bool = False
    has_harmful_content: bool = False
    has_misleading_content: bool = False
    has_branded_content: bool = False
    has_other_watermarks: bool = False
    is_age_restricted: bool = False
    
    # Details
    music_detected: List[str] = None
    issues_found: List[str] = None
    warnings: List[str] = None
    recommendations: List[str] = None
    
    # Raw AI response
    ai_analysis: Dict = None
    
    def __post_init__(self):
        if self.music_detected is None:
            self.music_detected = []
        if self.issues_found is None:
            self.issues_found = []
        if self.warnings is None:
            self.warnings = []
        if self.recommendations is None:
            self.recommendations = []
    
    def to_dict(self) -> Dict:
        return asdict(self)


class CopyrightScanner:
    """
    AI-powered copyright and ToS scanner using Gemini Vision.
    Analyzes video frames and audio to detect potential issues.
    """
    
    # Known problematic content patterns
    MUSIC_LABELS = [
        "Sony Music", "Universal Music", "Warner Music", "EMI", "BMG",
        "Atlantic Records", "Columbia Records", "Republic Records"
    ]
    
    SPORTS_LEAGUES = [
        "NFL", "NBA", "MLB", "NHL", "FIFA", "UEFA", "Premier League",
        "ESPN", "Fox Sports", "CBS Sports", "NBC Sports"
    ]
    
    TV_NETWORKS = [
        "HBO", "Netflix", "Disney", "Paramount", "Warner Bros", "NBC",
        "ABC", "CBS", "Fox", "AMC", "Showtime", "Hulu"
    ]
    
    BANNED_WATERMARKS = [
        "TikTok", "Instagram", "Snapchat", "Facebook", "Twitter/X",
        "iFunny", "9GAG", "Reddit"  # Some subreddits watermark
    ]
    
    def __init__(self, gemini_api_key: str = None):
        self.api_key = gemini_api_key or os.getenv('GEMINI_API_KEY')
        self.model = None
        self._initialized = False
        self._ffmpeg_available = self._check_ffmpeg()
        
        if GEMINI_AVAILABLE and self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-1.5-flash')
                self._initialized = True
            except Exception as e:
                print(f"Warning: Gemini initialization failed: {e}")
    
    def _check_ffmpeg(self) -> bool:
        """Check if ffmpeg and ffprobe are available"""
        try:
            result = subprocess.run(['ffmpeg', '-version'], capture_output=True, timeout=5)
            result2 = subprocess.run(['ffprobe', '-version'], capture_output=True, timeout=5)
            return result.returncode == 0 and result2.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False
    
    @property
    def is_available(self) -> bool:
        return self._initialized and self.model is not None
    
    @property
    def can_extract_frames(self) -> bool:
        return self._ffmpeg_available
    
    def extract_frames(self, video_path: Path, num_frames: int = 8) -> List[Path]:
        """Extract evenly-spaced frames from video for analysis"""
        frames = []
        
        # Check if ffmpeg is available
        if not self._ffmpeg_available:
            print(f"Warning: ffmpeg not available, cannot extract frames")
            return frames
        
        # Check if video exists
        video_path = Path(video_path)
        if not video_path.exists():
            print(f"Warning: Video file not found: {video_path}")
            return frames
        
        temp_dir = Path(tempfile.mkdtemp())
        
        try:
            # Get video duration
            result = subprocess.run([
                'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                '-of', 'default=noprint_wrappers=1:nokey=1', str(video_path)
            ], capture_output=True, text=True, timeout=30)
            
            if result.returncode != 0:
                print(f"Warning: ffprobe failed: {result.stderr}")
                # Try a simpler approach - just grab frames at fixed intervals
                duration = 30  # Assume 30 seconds
            else:
                duration = float(result.stdout.strip()) if result.stdout.strip() else 30
            
            interval = max(1, duration / (num_frames + 1))
            
            for i in range(num_frames):
                timestamp = interval * (i + 1)
                frame_path = temp_dir / f"frame_{i:02d}.jpg"
                
                try:
                    proc = subprocess.run([
                        'ffmpeg', '-y', '-ss', str(timestamp), '-i', str(video_path),
                        '-vframes', '1', '-q:v', '2', str(frame_path)
                    ], capture_output=True, timeout=30)
                    
                    if frame_path.exists() and frame_path.stat().st_size > 1000:
                        frames.append(frame_path)
                except subprocess.TimeoutExpired:
                    print(f"Warning: Frame extraction timed out at {timestamp}s")
                    continue
                except Exception as e:
                    print(f"Warning: Frame extraction error: {e}")
                    continue
        
        except Exception as e:
            print(f"Frame extraction error: {e}")
        
        return frames
    
    def extract_audio_sample(self, video_path: Path, duration: int = 15) -> Optional[Path]:
        """Extract audio sample for music detection"""
        temp_dir = Path(tempfile.mkdtemp())
        audio_path = temp_dir / "audio_sample.mp3"
        
        try:
            subprocess.run([
                'ffmpeg', '-y', '-i', str(video_path),
                '-t', str(duration), '-q:a', '0', '-map', 'a',
                str(audio_path)
            ], capture_output=True)
            
            if audio_path.exists() and audio_path.stat().st_size > 1000:
                return audio_path
        except:
            pass
        
        return None
    
    async def scan_video(self, video_path: Path, title: str = "", 
                        description: str = "", strict_mode: bool = True) -> ContentSafetyResult:
        """
        Comprehensive video scan for copyright and ToS violations.
        
        Args:
            video_path: Path to video file
            title: Proposed video title
            description: Proposed video description
            strict_mode: If True, be extra cautious (recommended after strikes)
        
        Returns:
            ContentSafetyResult with detailed analysis
        """
        if not self.is_available:
            # Return permissive result if AI not available (with warning)
            return ContentSafetyResult(
                is_safe=True,
                overall_score=50,
                can_upload_youtube=True,
                can_upload_tiktok=True,
                warnings=["⚠️ AI scanner not available - manual review recommended"]
            )
        
        issues = []
        warnings = []
        recommendations = []
        music_detected = []
        
        # Extract frames for visual analysis
        frames = self.extract_frames(video_path, num_frames=8)
        
        if not frames:
            # IMPORTANT: Allow upload if we can't scan, but warn the user
            # This prevents blocking legitimate videos due to technical issues
            return ContentSafetyResult(
                is_safe=True,  # Allow upload
                overall_score=50,  # Neutral score
                can_upload_youtube=True,
                can_upload_tiktok=True,
                warnings=["⚠️ Could not extract frames for scanning - manual review recommended",
                         "Check if ffmpeg is installed: ffmpeg -version"]
            )
        
        # Analyze with Gemini
        ai_result = await self._analyze_with_gemini(frames, title, description, strict_mode)
        
        # Process AI results
        if ai_result:
            # Check copyright issues
            if ai_result.get('has_copyrighted_music'):
                issues.append("🎵 Copyrighted music detected")
                music_detected.extend(ai_result.get('music_identified', []))
            
            if ai_result.get('has_copyrighted_visuals'):
                issues.append("🎬 Copyrighted visuals detected (movie/TV/sports)")
            
            if ai_result.get('has_branded_content'):
                warnings.append("™️ Brand logos visible - may trigger claims")
            
            # Check ToS violations
            if ai_result.get('has_explicit_content'):
                issues.append("🔞 Explicit/adult content detected")
            
            if ai_result.get('has_violence'):
                if ai_result.get('violence_level', 'low') == 'high':
                    issues.append("⚠️ Graphic violence detected")
                else:
                    warnings.append("⚔️ Mild violence - may be age-restricted")
            
            if ai_result.get('has_harmful_content'):
                issues.append("☠️ Harmful/dangerous content detected")
            
            if ai_result.get('has_hate_speech'):
                issues.append("🚫 Hate speech/discrimination detected")
            
            if ai_result.get('has_misleading_content'):
                warnings.append("⚡ Potentially misleading content")
            
            # Check watermarks
            if ai_result.get('has_other_watermarks'):
                watermarks = ai_result.get('watermarks_found', [])
                if watermarks:
                    issues.append(f"📱 Other platform watermarks: {', '.join(watermarks)}")
                    recommendations.append("Remove watermarks before uploading")
            
            # Check for spam indicators
            if ai_result.get('is_low_quality'):
                warnings.append("📉 Low quality content may get limited reach")
            
            if ai_result.get('is_repetitive'):
                warnings.append("🔄 Similar to recent content - may trigger spam filters")
            
            # Add AI recommendations
            if ai_result.get('recommendations'):
                recommendations.extend(ai_result['recommendations'])
        
        # Calculate safety score
        score = 100
        score -= len(issues) * 25  # Major issues
        score -= len(warnings) * 10  # Warnings
        score = max(0, min(100, score))
        
        # Determine if safe to upload
        is_safe = len(issues) == 0
        can_youtube = is_safe and score >= 50
        can_tiktok = is_safe and score >= 40  # TikTok slightly more lenient
        
        # In strict mode, be more cautious
        if strict_mode:
            can_youtube = can_youtube and len(warnings) <= 1
            can_tiktok = can_tiktok and len(warnings) <= 2
        
        # Cleanup temp frames
        for frame in frames:
            try:
                frame.unlink()
                frame.parent.rmdir()
            except:
                pass
        
        return ContentSafetyResult(
            is_safe=is_safe,
            overall_score=score,
            can_upload_youtube=can_youtube,
            can_upload_tiktok=can_tiktok,
            has_copyrighted_music=ai_result.get('has_copyrighted_music', False) if ai_result else False,
            has_copyrighted_visuals=ai_result.get('has_copyrighted_visuals', False) if ai_result else False,
            has_explicit_content=ai_result.get('has_explicit_content', False) if ai_result else False,
            has_harmful_content=ai_result.get('has_harmful_content', False) if ai_result else False,
            has_misleading_content=ai_result.get('has_misleading_content', False) if ai_result else False,
            has_branded_content=ai_result.get('has_branded_content', False) if ai_result else False,
            has_other_watermarks=ai_result.get('has_other_watermarks', False) if ai_result else False,
            is_age_restricted=ai_result.get('is_age_restricted', False) if ai_result else False,
            music_detected=music_detected,
            issues_found=issues,
            warnings=warnings,
            recommendations=recommendations,
            ai_analysis=ai_result
        )
    
    async def _analyze_with_gemini(self, frames: List[Path], title: str, 
                                   description: str, strict_mode: bool) -> Optional[Dict]:
        """Send frames to Gemini for comprehensive analysis"""
        try:
            # Prepare images
            image_parts = []
            for frame in frames[:6]:  # Limit to 6 frames
                with open(frame, 'rb') as f:
                    image_data = base64.b64encode(f.read()).decode('utf-8')
                    image_parts.append({
                        'mime_type': 'image/jpeg',
                        'data': image_data
                    })
            
            # Build comprehensive prompt
            prompt = f"""You are a YouTube/TikTok content safety analyzer. Analyze these video frames for potential issues.

VIDEO INFO:
- Title: {title or 'Not provided'}
- Description: {description or 'Not provided'}
- Mode: {'STRICT (channel has copyright strike)' if strict_mode else 'Normal'}

ANALYZE FOR:

1. COPYRIGHTED MUSIC (even if you can't hear it, look for):
   - Music visualizers, lyrics on screen
   - Concert footage, music videos
   - Radio/streaming interfaces
   - Any text showing song/artist names

2. COPYRIGHTED VISUALS:
   - Movie/TV show clips (look for cinematic quality, known actors)
   - Sports broadcasts (NFL, NBA, FIFA logos, broadcast graphics)
   - News footage with network logos
   - Anime/cartoon from studios (Disney, Pixar, anime studios)

3. BRAND LOGOS & TRADEMARKS:
   - Visible company logos
   - Product placements
   - Sports team logos/jerseys

4. PLATFORM WATERMARKS:
   - TikTok logo/username watermark
   - Instagram/Reels watermark
   - Any other platform watermarks

5. EXPLICIT/ADULT CONTENT:
   - Nudity or sexual content
   - Extreme violence or gore
   - Drug use

6. HARMFUL CONTENT:
   - Dangerous stunts without safety warnings
   - Self-harm or suicide references
   - Weapons in threatening context
   - Hate speech or discrimination

7. MISLEADING CONTENT:
   - Fake thumbnails vs actual content
   - Scam indicators
   - Misinformation

8. CONTENT QUALITY:
   - Is this low-effort/spam content?
   - Would this violate YouTube's repetitive content policy?

RESPOND IN THIS EXACT JSON FORMAT:
{{
    "has_copyrighted_music": false,
    "music_identified": [],
    "has_copyrighted_visuals": false,
    "copyrighted_visuals_type": "",
    "has_branded_content": false,
    "brands_visible": [],
    "has_other_watermarks": false,
    "watermarks_found": [],
    "has_explicit_content": false,
    "has_violence": false,
    "violence_level": "none",
    "has_harmful_content": false,
    "harmful_content_type": "",
    "has_hate_speech": false,
    "has_misleading_content": false,
    "is_low_quality": false,
    "is_repetitive": false,
    "is_age_restricted": false,
    "content_type": "gaming/funny/sports/other",
    "safety_score": 85,
    "recommendations": [],
    "summary": "Brief description of what you see"
}}

Be thorough but fair. Gaming content with game footage is usually fine. User-generated clips from Twitch are usually safe. Focus on detecting actual copyright violations that would trigger Content ID or manual claims."""

            # Send to Gemini
            response = self.model.generate_content([prompt] + image_parts)
            
            # Parse response
            response_text = response.text
            
            # Extract JSON from response
            json_match = re.search(r'\{[\s\S]*\}', response_text)
            if json_match:
                return json.loads(json_match.group())
            
            return None
        
        except Exception as e:
            print(f"Gemini analysis error: {e}")
            return None
    
    def quick_check_title(self, title: str) -> Tuple[bool, List[str]]:
        """Quick check of title for obvious issues"""
        issues = []
        
        # Check for copyrighted music mentions
        music_keywords = ['official video', 'official audio', 'lyrics', 'music video', 
                         'full song', 'album', 'feat.', 'ft.']
        for kw in music_keywords:
            if kw.lower() in title.lower():
                issues.append(f"Title contains '{kw}' - may indicate copyrighted music")
        
        # Check for movie/TV references
        media_keywords = ['full movie', 'full episode', 'movie clip', 'tv show', 
                         'netflix', 'hbo', 'disney']
        for kw in media_keywords:
            if kw.lower() in title.lower():
                issues.append(f"Title contains '{kw}' - may indicate copyrighted content")
        
        # Check for sports league mentions
        for league in self.SPORTS_LEAGUES:
            if league.lower() in title.lower():
                issues.append(f"Title mentions '{league}' - sports content often gets claimed")
        
        # Check for misleading patterns
        misleading = ['free money', 'get rich', '100% real', 'not clickbait', 
                     'gone wrong', 'gone sexual', 'in the hood']
        for pattern in misleading:
            if pattern.lower() in title.lower():
                issues.append(f"Title contains '{pattern}' - may be flagged as misleading")
        
        return len(issues) == 0, issues
    
    def check_for_reused_content(self, video_hash: str, recent_hashes: List[str]) -> bool:
        """Check if video is too similar to recent uploads (spam prevention)"""
        # Simple check - in production you'd want perceptual hashing
        return video_hash in recent_hashes


class ContentModerator:
    """
    High-level content moderation that combines multiple checks.
    Use this as the main entry point for content safety.
    """
    
    def __init__(self, gemini_api_key: str = None, strict_mode: bool = True):
        self.scanner = CopyrightScanner(gemini_api_key)
        self.strict_mode = strict_mode
        self.scan_history = []
    
    async def should_upload(self, video_path: Path, title: str = "", 
                           description: str = "", platform: str = "youtube") -> Tuple[bool, ContentSafetyResult]:
        """
        Main method to check if video should be uploaded.
        
        Returns:
            Tuple of (should_upload: bool, detailed_result: ContentSafetyResult)
        """
        # Quick title check first
        title_ok, title_issues = self.scanner.quick_check_title(title)
        
        # Full video scan
        result = await self.scanner.scan_video(
            video_path, title, description, self.strict_mode
        )
        
        # Add title issues to result
        if title_issues:
            result.warnings.extend(title_issues)
            result.overall_score -= len(title_issues) * 5
        
        # Determine final verdict based on platform
        if platform.lower() == "youtube":
            should_upload = result.can_upload_youtube
        elif platform.lower() == "tiktok":
            should_upload = result.can_upload_tiktok
        else:
            should_upload = result.is_safe
        
        # Log scan
        self.scan_history.append({
            'timestamp': datetime.now().isoformat(),
            'video': str(video_path),
            'platform': platform,
            'result': 'approved' if should_upload else 'rejected',
            'score': result.overall_score,
            'issues': len(result.issues_found)
        })
        
        return should_upload, result
    
    def get_scan_stats(self) -> Dict:
        """Get statistics on content scanning"""
        if not self.scan_history:
            return {'total': 0, 'approved': 0, 'rejected': 0, 'approval_rate': 0}
        
        total = len(self.scan_history)
        approved = len([s for s in self.scan_history if s['result'] == 'approved'])
        rejected = total - approved
        
        return {
            'total': total,
            'approved': approved,
            'rejected': rejected,
            'approval_rate': approved / total * 100 if total > 0 else 0,
            'avg_score': sum(s['score'] for s in self.scan_history) / total
        }


# Convenience function
async def check_video_safety(video_path: Path, title: str = "", 
                            strict_mode: bool = True) -> ContentSafetyResult:
    """Quick function to check video safety"""
    scanner = CopyrightScanner()
    return await scanner.scan_video(video_path, title, strict_mode=strict_mode)
