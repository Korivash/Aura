"""
Clip downloader using yt-dlp (primary) with direct URL fallback
"""

import subprocess
import requests
from pathlib import Path
from typing import Optional, Tuple
import os
import re
import shutil


class DownloadError(Exception):
    """Custom exception for download errors"""
    pass


class ClipDownloader:
    """
    Downloads Twitch clips using yt-dlp (recommended for Twitch)
    """
    
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        self._verify_ytdlp()
    
    def _verify_ytdlp(self):
        """Verify yt-dlp is installed"""
        try:
            result = subprocess.run(
                ["yt-dlp", "--version"],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            if result.returncode == 0:
                print(f"✅ yt-dlp version: {result.stdout.strip()}")
        except FileNotFoundError:
            print("⚠️ yt-dlp not found - install with: pip install yt-dlp")
    
    def _sanitize_filename(self, filename: str) -> str:
        """Remove invalid characters from filename"""
        filename = re.sub(r'[<>:"/\\|?*]', '', filename)
        if len(filename) > 200:
            filename = filename[:200]
        return filename
    
    def _get_file_path(self, clip_id: str, extension: str = "mp4") -> Path:
        """Generate output file path for a clip"""
        filename = f"{clip_id}.{extension}"
        return self.output_dir / filename
    
    def download_with_ytdlp(self, url: str, clip_id: str) -> Tuple[Path, float]:
        """
        Download clip using yt-dlp (best method for Twitch)
        
        Args:
            url: Clip page URL
            clip_id: Clip ID for filename
            
        Returns:
            Tuple of (file path, file size in MB)
        """
        output_template = str(self.output_dir / f"{clip_id}.%(ext)s")
        
        cmd = [
            "yt-dlp",
            "-f", "best[ext=mp4]/best",
            "-o", output_template,
            "--no-playlist",
            "--no-warnings",
            "--no-progress",
            "--retries", "3",
            "--fragment-retries", "3",
            url
        ]
        
        try:
            # Use CREATE_NO_WINDOW on Windows to hide console
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=180,  # 3 minute timeout
                creationflags=creationflags
            )
            
            if result.returncode != 0:
                error_msg = result.stderr or result.stdout or "Unknown error"
                raise DownloadError(f"yt-dlp failed: {error_msg[:200]}")
            
            # Find the downloaded file
            for ext in ['mp4', 'mkv', 'webm', 'flv', 'ts']:
                potential_path = self._get_file_path(clip_id, ext)
                if potential_path.exists() and potential_path.stat().st_size > 1000:
                    file_size_mb = potential_path.stat().st_size / (1024 * 1024)
                    return potential_path, file_size_mb
            
            raise DownloadError("Downloaded file not found after yt-dlp completed")
            
        except subprocess.TimeoutExpired:
            raise DownloadError("Download timed out after 180 seconds")
        except FileNotFoundError:
            raise DownloadError("yt-dlp not installed - run: pip install yt-dlp")
    
    def download_direct(self, url: str, clip_id: str) -> Tuple[Path, float]:
        """
        Download clip directly from URL (fallback method)
        
        Args:
            url: Direct video URL
            clip_id: Clip ID for filename
            
        Returns:
            Tuple of (file path, file size in MB)
        """
        output_path = self._get_file_path(clip_id)
        
        try:
            response = self._session.get(url, stream=True, timeout=60)
            response.raise_for_status()
            
            content_type = response.headers.get('content-type', '')
            if 'video' not in content_type and 'octet-stream' not in content_type:
                raise DownloadError(f"Not a video file: {content_type}")
            
            with open(output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            file_size_mb = output_path.stat().st_size / (1024 * 1024)
            
            if file_size_mb < 0.01:  # Less than 10KB
                raise DownloadError("Downloaded file too small")
            
            return output_path, file_size_mb
            
        except requests.RequestException as e:
            if output_path.exists():
                output_path.unlink()
            raise DownloadError(f"Direct download failed: {e}")
    
    def download_clip(
        self, 
        clip_url: str, 
        download_url: str,
        clip_id: str,
        prefer_ytdlp: bool = True  # Changed default to prefer yt-dlp
    ) -> Tuple[Path, float]:
        """
        Download a clip using the best available method
        
        Args:
            clip_url: Twitch clip page URL
            download_url: Direct video URL (often doesn't work anymore)
            clip_id: Clip ID
            prefer_ytdlp: Use yt-dlp first (recommended for Twitch)
            
        Returns:
            Tuple of (file path, file size in MB)
        """
        errors = []
        
        # yt-dlp is the most reliable for Twitch clips
        if prefer_ytdlp:
            try:
                return self.download_with_ytdlp(clip_url, clip_id)
            except DownloadError as e:
                errors.append(f"yt-dlp: {e}")
        
        # Try direct URL as fallback
        if download_url:
            try:
                return self.download_direct(download_url, clip_id)
            except DownloadError as e:
                errors.append(f"Direct: {e}")
        
        # If yt-dlp wasn't tried first, try it now
        if not prefer_ytdlp:
            try:
                return self.download_with_ytdlp(clip_url, clip_id)
            except DownloadError as e:
                errors.append(f"yt-dlp: {e}")
        
        raise DownloadError(f"All download methods failed: {'; '.join(errors)}")
    
    def validate_download(self, file_path: Path, min_size_kb: int = 50) -> bool:
        """
        Validate a downloaded file
        
        Args:
            file_path: Path to downloaded file
            min_size_kb: Minimum file size in KB
            
        Returns:
            True if valid, False otherwise
        """
        if not file_path.exists():
            return False
        
        file_size_kb = file_path.stat().st_size / 1024
        if file_size_kb < min_size_kb:
            return False
        
        # Check if it's a valid video file by reading magic bytes
        try:
            with open(file_path, 'rb') as f:
                header = f.read(32)
            
            # MP4/MOV magic bytes (ftyp)
            if b'ftyp' in header:
                return True
            # WebM magic bytes
            if header.startswith(b'\x1a\x45\xdf\xa3'):
                return True
            # FLV magic bytes
            if header.startswith(b'FLV'):
                return True
            # MPEG-TS magic bytes
            if header.startswith(b'\x47') or b'\x47\x40' in header[:4]:
                return True
            # AVI magic bytes
            if header.startswith(b'RIFF') and b'AVI ' in header:
                return True
            # MKV magic bytes
            if header.startswith(b'\x1a\x45\xdf\xa3'):
                return True
            
            # If we got a decent file size, assume it's valid
            if file_size_kb > 500:  # > 500KB probably valid
                return True
                
            return False
            
        except Exception:
            return False
    
    def cleanup_failed_download(self, clip_id: str):
        """Remove partial/failed downloads"""
        for ext in ['mp4', 'mkv', 'webm', 'flv', 'ts', 'part', 'ytdl', 'temp']:
            file_path = self._get_file_path(clip_id, ext)
            if file_path.exists():
                try:
                    file_path.unlink()
                except Exception:
                    pass
