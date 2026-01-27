"""
Gemini AI integration for clip analysis and content generation
"""

import google.generativeai as genai
from pathlib import Path
from typing import Dict, List, Optional, Any
import json
import re
from dataclasses import dataclass


@dataclass
class AIAnalysisResult:
    """Result from AI analysis of a clip"""
    clip_id: str
    highlight_start: float
    highlight_end: float
    titles: List[str]
    video_bio: str
    thumbnail_description: str
    tags: List[str]
    caption_suggestions: List[str]
    virality_score: int  # 1-10
    content_warnings: List[str]
    raw_response: str
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            "clip_id": self.clip_id,
            "highlight_start": self.highlight_start,
            "highlight_end": self.highlight_end,
            "titles": self.titles,
            "video_bio": self.video_bio,
            "thumbnail_description": self.thumbnail_description,
            "tags": self.tags,
            "caption_suggestions": self.caption_suggestions,
            "virality_score": self.virality_score,
            "content_warnings": self.content_warnings
        }


class GeminiAnalyzer:
    """
    Gemini AI analyzer for Twitch clips
    """
    
    def __init__(self, api_key: str, model: str = "gemini-2.5-flash"):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(model)
        
        # Configure generation parameters
        self.generation_config = {
            "temperature": 0.7,
            "top_p": 0.95,
            "top_k": 40,
            "max_output_tokens": 2048,
        }
    
    def _build_analysis_prompt(
        self,
        clip_title: str,
        streamer_name: str,
        game_name: str,
        duration: float,
        view_count: int
    ) -> str:
        """Build the analysis prompt for Gemini"""
        return f"""You are a viral content expert specializing in YouTube Shorts optimization.

Analyze this Twitch clip and generate optimized content for a YouTube Short:

CLIP INFORMATION:
- Original Title: {clip_title}
- Streamer: {streamer_name}
- Game: {game_name}
- Duration: {duration:.1f} seconds
- Current Views: {view_count:,}

YOUR TASK:
Generate optimized metadata for converting this clip into a viral YouTube Short.

Respond with ONLY a valid JSON object (no markdown, no code blocks) with this exact structure:
{{
    "highlight_start": 0,
    "highlight_end": {min(duration, 60)},
    "titles": [
        "Title 1 (under 60 chars, hook + emotion)",
        "Title 2 (alternative angle)",
        "Title 3 (curiosity gap style)"
    ],
    "video_bio": "Engaging description under 200 chars with call to action",
    "thumbnail_description": "Vivid description for thumbnail generation: emotion, action, colors",
    "tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "gaming", "shorts", "viral"],
    "caption_suggestions": [
        "Opening hook text for first 3 seconds",
        "Key moment caption",
        "Ending caption or CTA"
    ],
    "virality_score": 7,
    "content_warnings": []
}}

OPTIMIZATION GUIDELINES:
1. Titles: Use power words (INSANE, EPIC, UNBELIEVABLE), numbers, or questions
2. Keep Shorts under 60 seconds (ideal: 30-45 seconds)
3. Tags should include game name, streamer name variations, and trending gaming tags
4. Thumbnail description should capture the most dramatic/emotional moment
5. Virality score: Rate 1-10 based on shock value, relatability, and shareability
6. Content warnings: List any potential issues (violence, language, controversial topics)

Remember: Output ONLY the JSON object, no other text."""
    
    def _parse_json_response(self, response_text: str) -> Dict:
        """Parse JSON from AI response, handling various formats and truncation"""
        # Try direct JSON parse first
        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            pass
        
        # Try to extract JSON from markdown code blocks
        json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', response_text)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try to find JSON object in the text
        json_match = re.search(r'\{[\s\S]*\}', response_text)
        if json_match:
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                # Try to repair truncated JSON
                json_text = json_match.group(0)
                repaired = self._repair_truncated_json(json_text)
                if repaired:
                    try:
                        return json.loads(repaired)
                    except json.JSONDecodeError:
                        pass
        
        # Try to find partial JSON starting with {
        json_match = re.search(r'\{[\s\S]*', response_text)
        if json_match:
            repaired = self._repair_truncated_json(json_match.group(0))
            if repaired:
                try:
                    return json.loads(repaired)
                except json.JSONDecodeError:
                    pass
        
        raise ValueError(f"Could not parse JSON from response: {response_text[:200]}...")
    
    def _repair_truncated_json(self, json_text: str) -> str:
        """Attempt to repair truncated JSON by closing open brackets and quotes"""
        # Count open brackets and braces
        open_braces = json_text.count('{') - json_text.count('}')
        open_brackets = json_text.count('[') - json_text.count(']')
        
        # Check if we're in an unclosed string
        in_string = False
        escaped = False
        for char in json_text:
            if escaped:
                escaped = False
                continue
            if char == '\\':
                escaped = True
                continue
            if char == '"':
                in_string = not in_string
        
        repaired = json_text.rstrip()
        
        # Remove trailing partial content (incomplete key/value)
        # Look for last complete value
        if in_string:
            # Close the string
            repaired += '"'
            in_string = False
        
        # Remove trailing comma or colon if present
        repaired = repaired.rstrip(',: \t\n')
        
        # If we're in the middle of an array, close it
        if repaired.endswith('['):
            repaired += ']'
            open_brackets -= 1
        
        # Close remaining brackets and braces
        repaired += ']' * max(0, open_brackets)
        repaired += '}' * max(0, open_braces)
        
        return repaired
    
    def analyze_clip(
        self,
        clip_id: str,
        clip_title: str,
        streamer_name: str,
        game_name: str,
        duration: float,
        view_count: int
    ) -> AIAnalysisResult:
        """
        Analyze a clip and generate optimized content
        
        Args:
            clip_id: Unique clip identifier
            clip_title: Original clip title
            streamer_name: Name of the streamer
            game_name: Name of the game
            duration: Clip duration in seconds
            view_count: Current view count
            
        Returns:
            AIAnalysisResult with optimized content
        """
        prompt = self._build_analysis_prompt(
            clip_title=clip_title,
            streamer_name=streamer_name,
            game_name=game_name,
            duration=duration,
            view_count=view_count
        )
        
        response = self.model.generate_content(
            prompt,
            generation_config=self.generation_config
        )
        
        response_text = response.text
        
        try:
            parsed = self._parse_json_response(response_text)
        except ValueError as e:
            # Return fallback result on parse error
            print(f"⚠️ JSON parse warning for {clip_id}, using fallback: {str(e)[:100]}")
            return AIAnalysisResult(
                clip_id=clip_id,
                highlight_start=0,
                highlight_end=min(duration, 60),
                titles=[
                    f"{streamer_name}: {clip_title[:40]}",
                    f"INSANE {game_name} Moment! 😱",
                    f"You Won't Believe This {game_name} Play!"
                ],
                video_bio=f"Epic gaming moment from {streamer_name}! 🎮 Don't miss this!",
                thumbnail_description=f"Intense {game_name} gaming moment with dramatic reaction",
                tags=[game_name.lower().replace(' ', ''), streamer_name.lower(), "gaming", "shorts", "viral", "epic", "twitch"],
                caption_suggestions=["Wait for it...", "This is INSANE!", "Follow for more!"],
                virality_score=6,
                content_warnings=[],
                raw_response=response_text
            )
        
        return AIAnalysisResult(
            clip_id=clip_id,
            highlight_start=parsed.get("highlight_start", 0),
            highlight_end=parsed.get("highlight_end", min(duration, 60)),
            titles=parsed.get("titles", [clip_title]),
            video_bio=parsed.get("video_bio", f"Epic moment from {streamer_name}!"),
            thumbnail_description=parsed.get("thumbnail_description", "Gaming moment"),
            tags=parsed.get("tags", ["gaming", "shorts", "viral"]),
            caption_suggestions=parsed.get("caption_suggestions", []),
            virality_score=parsed.get("virality_score", 5),
            content_warnings=parsed.get("content_warnings", []),
            raw_response=response_text
        )
    
    def analyze_clip_with_video(
        self,
        clip_id: str,
        video_path: Path,
        clip_title: str,
        streamer_name: str,
        game_name: str,
        duration: float,
        view_count: int
    ) -> AIAnalysisResult:
        """
        Analyze a clip using the actual video file (if model supports video)
        
        Note: This requires Gemini 1.5 Pro with video capability
        Falls back to text-only analysis if video upload fails
        """
        try:
            # Upload video to Gemini
            video_file = genai.upload_file(str(video_path))
            
            prompt = f"""Analyze this Twitch clip video and generate optimized content for a YouTube Short.

CLIP INFORMATION:
- Original Title: {clip_title}
- Streamer: {streamer_name}
- Game: {game_name}
- Duration: {duration:.1f} seconds
- Current Views: {view_count:,}

Watch the video and identify:
1. The most exciting/viral moment (provide timestamp range)
2. Key visual elements for thumbnail
3. Emotional high points

Respond with ONLY a valid JSON object:
{{
    "highlight_start": <seconds>,
    "highlight_end": <seconds>,
    "titles": ["Title 1", "Title 2", "Title 3"],
    "video_bio": "Description under 200 chars",
    "thumbnail_description": "Vivid thumbnail description",
    "tags": ["tag1", "tag2", ...],
    "caption_suggestions": ["Opening hook", "Key moment", "Ending CTA"],
    "virality_score": <1-10>,
    "content_warnings": []
}}"""
            
            response = self.model.generate_content(
                [video_file, prompt],
                generation_config=self.generation_config
            )
            
            response_text = response.text
            parsed = self._parse_json_response(response_text)
            
            return AIAnalysisResult(
                clip_id=clip_id,
                highlight_start=parsed.get("highlight_start", 0),
                highlight_end=parsed.get("highlight_end", min(duration, 60)),
                titles=parsed.get("titles", [clip_title]),
                video_bio=parsed.get("video_bio", f"Epic moment from {streamer_name}!"),
                thumbnail_description=parsed.get("thumbnail_description", "Gaming moment"),
                tags=parsed.get("tags", ["gaming", "shorts", "viral"]),
                caption_suggestions=parsed.get("caption_suggestions", []),
                virality_score=parsed.get("virality_score", 5),
                content_warnings=parsed.get("content_warnings", []),
                raw_response=response_text
            )
            
        except Exception as e:
            # Fall back to text-only analysis
            return self.analyze_clip(
                clip_id=clip_id,
                clip_title=clip_title,
                streamer_name=streamer_name,
                game_name=game_name,
                duration=duration,
                view_count=view_count
            )
    
    def generate_thumbnail_prompt(self, description: str, style: str = "dramatic") -> str:
        """
        Generate an optimized prompt for thumbnail image generation
        
        Args:
            description: Thumbnail description from analysis
            style: Visual style (dramatic, colorful, minimal)
            
        Returns:
            Optimized prompt for image generation
        """
        style_modifiers = {
            "dramatic": "cinematic lighting, high contrast, intense atmosphere",
            "colorful": "vibrant colors, eye-catching, bold saturation",
            "minimal": "clean composition, focused subject, simple background",
            "gaming": "neon accents, dynamic action, gaming aesthetic"
        }
        
        modifier = style_modifiers.get(style, style_modifiers["dramatic"])
        
        prompt = f"""Create a YouTube thumbnail:

{description}

Style: {modifier}

Requirements:
- High visual impact
- Clear focal point
- Text-friendly composition (leave space for title)
- 16:9 aspect ratio optimized for thumbnails
- Professional gaming content aesthetic"""
        
        return prompt
    
    def batch_analyze(
        self,
        clips: List[Dict[str, Any]],
        analyze_video: bool = False
    ) -> List[AIAnalysisResult]:
        """
        Analyze multiple clips in batch
        
        Args:
            clips: List of clip dictionaries with required metadata
            analyze_video: Whether to use video analysis (slower but more accurate)
            
        Returns:
            List of AIAnalysisResult objects
        """
        results = []
        
        for clip in clips:
            try:
                if analyze_video and clip.get("video_path"):
                    result = self.analyze_clip_with_video(
                        clip_id=clip["clip_id"],
                        video_path=Path(clip["video_path"]),
                        clip_title=clip["title"],
                        streamer_name=clip["streamer_name"],
                        game_name=clip.get("game_name", "Gaming"),
                        duration=clip["duration"],
                        view_count=clip.get("view_count", 0)
                    )
                else:
                    result = self.analyze_clip(
                        clip_id=clip["clip_id"],
                        clip_title=clip["title"],
                        streamer_name=clip["streamer_name"],
                        game_name=clip.get("game_name", "Gaming"),
                        duration=clip["duration"],
                        view_count=clip.get("view_count", 0)
                    )
                results.append(result)
                
            except Exception as e:
                # Create a minimal result on error
                results.append(AIAnalysisResult(
                    clip_id=clip["clip_id"],
                    highlight_start=0,
                    highlight_end=min(clip["duration"], 60),
                    titles=[clip["title"]],
                    video_bio=f"Check out this clip from {clip['streamer_name']}!",
                    thumbnail_description="Gaming moment",
                    tags=["gaming", "shorts", "viral"],
                    caption_suggestions=[],
                    virality_score=5,
                    content_warnings=[f"Analysis error: {str(e)}"],
                    raw_response=""
                ))
        
        return results
