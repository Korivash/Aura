"""
Video processing for creating YouTube Shorts from Twitch clips
Uses MoviePy which bundles its own FFmpeg - no system install required!
"""

import os
import sys
import warnings
from pathlib import Path
from typing import Optional, Tuple
import tempfile
import subprocess

# Suppress moviepy warnings about incomplete frames
warnings.filterwarnings("ignore", message=".*bytes wanted but.*bytes read.*")
warnings.filterwarnings("ignore", category=UserWarning, module="moviepy")

# Try to find and configure FFmpeg
FFMPEG_PATH = None

def find_ffmpeg():
    """Find FFmpeg binary"""
    global FFMPEG_PATH
    
    # Method 1: Try imageio-ffmpeg (preferred)
    try:
        import imageio_ffmpeg
        path = imageio_ffmpeg.get_ffmpeg_exe()
        if path and os.path.exists(path):
            FFMPEG_PATH = path
            return path
    except ImportError:
        pass
    
    # Method 2: Check if ffmpeg is in PATH
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        if result.returncode == 0:
            FFMPEG_PATH = "ffmpeg"
            return "ffmpeg"
    except FileNotFoundError:
        pass
    
    # Method 3: Common Windows locations
    if os.name == 'nt':
        common_paths = [
            r"C:\ffmpeg\bin\ffmpeg.exe",
            r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
            r"C:\Program Files (x86)\ffmpeg\bin\ffmpeg.exe",
            os.path.expanduser(r"~\ffmpeg\bin\ffmpeg.exe"),
        ]
        for path in common_paths:
            if os.path.exists(path):
                FFMPEG_PATH = path
                return path
    
    return None

# Find FFmpeg on module load
find_ffmpeg()

# Configure MoviePy to use our FFmpeg
if FFMPEG_PATH:
    os.environ["IMAGEIO_FFMPEG_EXE"] = FFMPEG_PATH

try:
    from moviepy.editor import VideoFileClip, TextClip, CompositeVideoClip
    from moviepy.config import change_settings
    MOVIEPY_AVAILABLE = True
    
    # Configure MoviePy with FFmpeg path
    if FFMPEG_PATH:
        change_settings({"FFMPEG_BINARY": FFMPEG_PATH})
except ImportError:
    MOVIEPY_AVAILABLE = False


class VideoProcessingError(Exception):
    """Custom exception for video processing errors"""
    pass


class VideoProcessor:
    """
    Video processor for creating YouTube Shorts
    Uses MoviePy with bundled FFmpeg - no system installation required
    """
    
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._verify_dependencies()
    
    def _verify_dependencies(self):
        """Verify required dependencies are available"""
        global FFMPEG_PATH
        
        if not MOVIEPY_AVAILABLE:
            raise VideoProcessingError(
                "MoviePy not installed. Run: pip install moviepy imageio-ffmpeg"
            )
        
        if FFMPEG_PATH:
            print(f"✅ Using FFmpeg from: {FFMPEG_PATH}")
        else:
            # Try to download via imageio-ffmpeg
            try:
                import imageio_ffmpeg
                ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
                if ffmpeg_path and os.path.exists(ffmpeg_path):
                    FFMPEG_PATH = ffmpeg_path
                    change_settings({"FFMPEG_BINARY": FFMPEG_PATH})
                    print(f"✅ Using FFmpeg from: {ffmpeg_path}")
                    return
            except Exception as e:
                pass
            
            print("⚠️ FFmpeg not found! Video processing may fail.")
            print("   Install with: pip install imageio-ffmpeg")
            print("   Or download FFmpeg from: https://ffmpeg.org/download.html")
    
    def get_video_info(self, video_path: Path) -> dict:
        """
        Get video metadata
        
        Args:
            video_path: Path to video file
            
        Returns:
            Dictionary with video info (duration, width, height, fps)
        """
        try:
            with VideoFileClip(str(video_path)) as clip:
                return {
                    "duration": clip.duration,
                    "width": clip.w,
                    "height": clip.h,
                    "fps": clip.fps,
                    "codec": "unknown"  # MoviePy doesn't easily expose this
                }
        except Exception as e:
            raise VideoProcessingError(f"Failed to read video info: {e}")
    
    def trim_video(
        self,
        input_path: Path,
        output_path: Path,
        start_time: float,
        end_time: float,
        **kwargs  # Accept extra args for compatibility
    ) -> Path:
        """
        Trim video to specified time range
        
        Args:
            input_path: Source video path
            output_path: Output video path
            start_time: Start time in seconds
            end_time: End time in seconds
            
        Returns:
            Path to trimmed video
        """
        try:
            with VideoFileClip(str(input_path)) as clip:
                # Clamp end_time to video duration
                end_time = min(end_time, clip.duration)
                
                trimmed = clip.subclip(start_time, end_time)
                trimmed.write_videofile(
                    str(output_path),
                    codec='libx264',
                    audio_codec='aac',
                    temp_audiofile=tempfile.mktemp(suffix='.m4a'),
                    remove_temp=True,
                    logger=None  # Suppress verbose output
                )
            
            return output_path
            
        except Exception as e:
            raise VideoProcessingError(f"Trim failed: {e}")
    
    def convert_to_shorts_format(
        self,
        input_path: Path,
        output_path: Path,
        target_width: int = 1080,
        target_height: int = 1920,
        max_duration: float = 60.0
    ) -> Path:
        """
        Convert video to YouTube Shorts format (9:16 vertical)
        
        Args:
            input_path: Source video path
            output_path: Output video path
            target_width: Target width (default 1080 for Shorts)
            target_height: Target height (default 1920 for Shorts)
            max_duration: Maximum duration in seconds
            
        Returns:
            Path to converted video
        """
        try:
            with VideoFileClip(str(input_path)) as clip:
                # Limit duration
                if clip.duration > max_duration:
                    clip = clip.subclip(0, max_duration)
                
                # Calculate crop for 9:16 aspect ratio
                src_width, src_height = clip.w, clip.h
                target_aspect = target_width / target_height
                src_aspect = src_width / src_height
                
                if src_aspect > target_aspect:
                    # Source is wider - crop sides
                    new_width = int(src_height * target_aspect)
                    x1 = (src_width - new_width) // 2
                    x2 = x1 + new_width
                    cropped = clip.crop(x1=x1, x2=x2)
                else:
                    # Source is taller - crop top/bottom
                    new_height = int(src_width / target_aspect)
                    y1 = (src_height - new_height) // 2
                    y2 = y1 + new_height
                    cropped = clip.crop(y1=y1, y2=y2)
                
                # Resize to target dimensions
                resized = cropped.resize((target_width, target_height))
                
                resized.write_videofile(
                    str(output_path),
                    codec='libx264',
                    audio_codec='aac',
                    temp_audiofile=tempfile.mktemp(suffix='.m4a'),
                    remove_temp=True,
                    logger=None
                )
            
            return output_path
            
        except Exception as e:
            raise VideoProcessingError(f"Conversion failed: {e}")
    
    def add_text_overlay(
        self,
        input_path: Path,
        output_path: Path,
        text: str,
        position: str = "top",
        font_size: int = 48,
        font_color: str = "white",
        **kwargs  # Accept extra args for compatibility
    ) -> Path:
        """
        Add text overlay to video
        
        Args:
            input_path: Source video path
            output_path: Output video path
            text: Text to overlay
            position: Position (top, center, bottom)
            font_size: Font size
            font_color: Font color
            
        Returns:
            Path to output video
        """
        try:
            with VideoFileClip(str(input_path)) as video:
                # Create text clip
                try:
                    txt_clip = TextClip(
                        text,
                        fontsize=font_size,
                        color=font_color,
                        font='Arial',
                        stroke_color='black',
                        stroke_width=2
                    )
                except Exception:
                    # If TextClip fails (missing ImageMagick), skip overlay
                    print("⚠️ Text overlay skipped (ImageMagick not available)")
                    video.write_videofile(
                        str(output_path),
                        codec='libx264',
                        audio_codec='aac',
                        logger=None
                    )
                    return output_path
                
                txt_clip = txt_clip.set_duration(video.duration)
                
                # Position mapping
                if position == "top":
                    txt_clip = txt_clip.set_position(('center', 50))
                elif position == "center":
                    txt_clip = txt_clip.set_position('center')
                else:  # bottom
                    txt_clip = txt_clip.set_position(('center', video.h - 100))
                
                # Composite
                final = CompositeVideoClip([video, txt_clip])
                
                final.write_videofile(
                    str(output_path),
                    codec='libx264',
                    audio_codec='aac',
                    temp_audiofile=tempfile.mktemp(suffix='.m4a'),
                    remove_temp=True,
                    logger=None
                )
            
            return output_path
            
        except Exception as e:
            raise VideoProcessingError(f"Text overlay failed: {e}")
    
    def extract_thumbnail(
        self,
        video_path: Path,
        output_path: Path,
        timestamp: float = None,
        width: int = 1280,
        height: int = 720
    ) -> Path:
        """
        Extract a thumbnail frame from video
        
        Args:
            video_path: Source video path
            output_path: Output image path
            timestamp: Time in seconds (None = middle of video)
            width: Output width
            height: Output height
            
        Returns:
            Path to thumbnail image
        """
        try:
            with VideoFileClip(str(video_path)) as clip:
                if timestamp is None:
                    timestamp = clip.duration / 2
                
                # Clamp timestamp to valid range
                timestamp = max(0, min(timestamp, clip.duration - 0.1))
                
                # Get frame and save
                frame = clip.get_frame(timestamp)
                
                # Use PIL if available for resizing, otherwise save as-is
                try:
                    from PIL import Image
                    import numpy as np
                    
                    img = Image.fromarray(frame)
                    img = img.resize((width, height), Image.LANCZOS)
                    img.save(str(output_path), quality=90)
                except ImportError:
                    # Fallback: save frame without resize using moviepy
                    clip.save_frame(str(output_path), t=timestamp)
            
            return output_path
            
        except Exception as e:
            raise VideoProcessingError(f"Thumbnail extraction failed: {e}")
    
    def create_short(
        self,
        input_path: Path,
        clip_id: str,
        start_time: float = 0,
        end_time: float = None,
        convert_vertical: bool = True,
        title_overlay: str = None,
        extract_thumbnail: bool = True,
        thumbnail_timestamp: float = None
    ) -> Tuple[Path, Optional[Path], float]:
        """
        Full pipeline to create a YouTube Short from a clip
        
        Args:
            input_path: Source video path
            clip_id: Clip ID for naming
            start_time: Highlight start time
            end_time: Highlight end time (None = full clip)
            convert_vertical: Convert to 9:16 vertical format
            title_overlay: Optional title text to overlay
            extract_thumbnail: Whether to extract a thumbnail
            thumbnail_timestamp: Custom timestamp for thumbnail
            
        Returns:
            Tuple of (short path, thumbnail path or None, duration)
        """
        info = self.get_video_info(input_path)
        
        if end_time is None:
            end_time = min(info["duration"], 60)
        
        # Ensure we don't exceed 60 seconds
        duration = min(end_time - start_time, 60)
        end_time = start_time + duration
        
        # Store duration for later use
        final_duration = duration
        
        # Create temp directory for intermediate files
        temp_dir = Path(tempfile.mkdtemp())
        
        try:
            current_video = input_path
            
            # Step 1: Trim if needed
            if start_time > 0 or end_time < info["duration"]:
                trimmed_path = temp_dir / "trimmed.mp4"
                current_video = self.trim_video(
                    current_video,
                    trimmed_path,
                    start_time,
                    end_time
                )
            
            # Step 2: Convert to vertical if requested
            if convert_vertical:
                vertical_path = temp_dir / "vertical.mp4"
                current_video = self.convert_to_shorts_format(
                    current_video,
                    vertical_path
                )
            
            # Step 3: Add title overlay if provided
            if title_overlay:
                overlay_path = temp_dir / "overlay.mp4"
                current_video = self.add_text_overlay(
                    current_video,
                    overlay_path,
                    title_overlay,
                    position="top"
                )
            
            # Final output
            output_path = self.output_dir / f"{clip_id}_short.mp4"
            
            # Copy final result
            import shutil
            shutil.copy2(str(current_video), str(output_path))
            
        finally:
            # Cleanup temp files
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)
        
        # Extract thumbnail if requested
        thumbnail_path = None
        if extract_thumbnail:
            thumbnail_dir = self.output_dir.parent / "thumbnails"
            thumbnail_dir.mkdir(parents=True, exist_ok=True)
            thumbnail_path = thumbnail_dir / f"{clip_id}_thumb.jpg"
            
            # Use highlight midpoint if no timestamp specified
            if thumbnail_timestamp is None:
                thumbnail_timestamp = final_duration / 3
            
            try:
                self.extract_thumbnail(
                    output_path,
                    thumbnail_path,
                    timestamp=thumbnail_timestamp
                )
            except Exception as e:
                print(f"⚠️ Thumbnail extraction failed: {e}")
                thumbnail_path = None
        
        # Get final duration from processed video
        try:
            final_info = self.get_video_info(output_path)
            final_duration = final_info["duration"]
        except Exception:
            pass  # Use calculated duration if we can't read the file
        
        return output_path, thumbnail_path, final_duration
