"""
YouTube Video Uploader

Handles uploading videos to YouTube with full metadata support,
thumbnail uploads, and scheduling capabilities.
"""

import os
import time
import random
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import json

try:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from googleapiclient.errors import HttpError
    YOUTUBE_API_AVAILABLE = True
except ImportError:
    YOUTUBE_API_AVAILABLE = False
    print("⚠️  YouTube API library not installed. Run: pip install google-api-python-client")

from .auth import YouTubeAuth, YouTubeAuthError


class UploadError(Exception):
    """Custom exception for upload errors"""
    pass


@dataclass
class UploadResult:
    """Result of a YouTube upload"""
    video_id: str
    title: str
    url: str
    status: str
    privacy_status: str
    published_at: Optional[str] = None
    scheduled_at: Optional[str] = None
    thumbnail_set: bool = False
    error: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class VideoMetadata:
    """Metadata for YouTube video upload"""
    title: str
    description: str
    tags: List[str]
    category_id: str = "20"  # Gaming
    privacy_status: str = "public"  # public, private, unlisted
    made_for_kids: bool = False
    default_language: str = "en"
    
    # Shorts-specific
    is_short: bool = True
    
    # Scheduling
    scheduled_publish_time: Optional[datetime] = None
    
    # Optional
    playlist_id: Optional[str] = None
    
    def to_youtube_body(self) -> Dict:
        """Convert to YouTube API request body"""
        body = {
            "snippet": {
                "title": self.title[:100],  # YouTube title limit
                "description": self.description[:5000],  # Description limit
                "tags": self.tags[:500] if self.tags else [],  # Tags limit
                "categoryId": self.category_id,
                "defaultLanguage": self.default_language
            },
            "status": {
                "privacyStatus": self.privacy_status,
                "selfDeclaredMadeForKids": self.made_for_kids
            }
        }
        
        # Add scheduling if specified
        if self.scheduled_publish_time:
            body["status"]["privacyStatus"] = "private"
            body["status"]["publishAt"] = self.scheduled_publish_time.isoformat() + "Z"
        
        return body


class YouTubeUploader:
    """
    YouTube Video Uploader with resumable upload support
    """
    
    # Retry configuration
    MAX_RETRIES = 10
    RETRIABLE_STATUS_CODES = [500, 502, 503, 504]
    RETRIABLE_EXCEPTIONS = (IOError,)
    
    # Category mapping for common categories
    CATEGORIES = {
        "gaming": "20",
        "entertainment": "24",
        "comedy": "23",
        "people": "22",
        "howto": "26",
        "science": "28",
        "sports": "17"
    }
    
    def __init__(
        self,
        auth: YouTubeAuth = None,
        default_category: str = "20",
        default_privacy: str = "public"
    ):
        """
        Initialize YouTube Uploader
        
        Args:
            auth: YouTubeAuth instance (creates new one if not provided)
            default_category: Default video category ID
            default_privacy: Default privacy status
        """
        if not YOUTUBE_API_AVAILABLE:
            raise UploadError("YouTube API library not installed")
        
        self.auth = auth or YouTubeAuth()
        self.default_category = default_category
        self.default_privacy = default_privacy
        self._youtube = None
    
    def _get_youtube(self):
        """Get authenticated YouTube API client"""
        if not self._youtube:
            credentials = self.auth.get_credentials()
            self._youtube = build('youtube', 'v3', credentials=credentials)
        return self._youtube
    
    def upload_video(
        self,
        video_path: Path,
        metadata: VideoMetadata,
        thumbnail_path: Path = None,
        notify_subscribers: bool = False,
        progress_callback: callable = None
    ) -> UploadResult:
        """
        Upload a video to YouTube
        
        Args:
            video_path: Path to video file
            metadata: VideoMetadata object with title, description, tags, etc.
            thumbnail_path: Optional path to thumbnail image
            notify_subscribers: Whether to notify channel subscribers
            progress_callback: Optional callback(progress, total) for upload progress
            
        Returns:
            UploadResult object with video ID and status
        """
        video_path = Path(video_path)
        
        if not video_path.exists():
            raise UploadError(f"Video file not found: {video_path}")
        
        # Get file size for progress tracking
        file_size = video_path.stat().st_size
        
        # Build request body
        body = metadata.to_youtube_body()
        
        # Add notification setting
        if notify_subscribers:
            body["status"]["notifySubscribers"] = True
        
        # Create media upload object
        media = MediaFileUpload(
            str(video_path),
            mimetype='video/*',
            resumable=True,
            chunksize=1024*1024  # 1MB chunks
        )
        
        # Build insert request
        youtube = self._get_youtube()
        request = youtube.videos().insert(
            part=",".join(body.keys()),
            body=body,
            media_body=media
        )
        
        # Execute upload with retry logic
        response = None
        retry = 0
        
        while response is None:
            try:
                status, response = request.next_chunk()
                
                if status and progress_callback:
                    progress_callback(status.resumable_progress, file_size)
                    
            except HttpError as e:
                if e.resp.status in self.RETRIABLE_STATUS_CODES:
                    retry = self._handle_retry(retry, e)
                else:
                    raise UploadError(f"Upload failed: {e}")
                    
            except self.RETRIABLE_EXCEPTIONS as e:
                retry = self._handle_retry(retry, e)
        
        video_id = response['id']
        video_url = f"https://www.youtube.com/watch?v={video_id}"
        
        # Upload thumbnail if provided
        thumbnail_set = False
        if thumbnail_path and Path(thumbnail_path).exists():
            try:
                self.set_thumbnail(video_id, thumbnail_path)
                thumbnail_set = True
            except Exception as e:
                print(f"⚠️  Thumbnail upload failed: {e}")
        
        # Add to playlist if specified
        if metadata.playlist_id:
            try:
                self.add_to_playlist(video_id, metadata.playlist_id)
            except Exception as e:
                print(f"⚠️  Failed to add to playlist: {e}")
        
        return UploadResult(
            video_id=video_id,
            title=metadata.title,
            url=video_url,
            status=response['status']['uploadStatus'],
            privacy_status=response['status']['privacyStatus'],
            published_at=response['snippet'].get('publishedAt'),
            scheduled_at=metadata.scheduled_publish_time.isoformat() if metadata.scheduled_publish_time else None,
            thumbnail_set=thumbnail_set
        )
    
    def _handle_retry(self, retry: int, error: Exception) -> int:
        """Handle retry logic with exponential backoff"""
        if retry >= self.MAX_RETRIES:
            raise UploadError(f"Maximum retries exceeded: {error}")
        
        retry += 1
        wait_time = random.random() * (2 ** retry)
        print(f"⚠️  Retry {retry}/{self.MAX_RETRIES} in {wait_time:.1f}s: {error}")
        time.sleep(wait_time)
        
        return retry
    
    def set_thumbnail(self, video_id: str, thumbnail_path: Path) -> bool:
        """
        Set custom thumbnail for a video
        
        Args:
            video_id: YouTube video ID
            thumbnail_path: Path to thumbnail image (JPG, PNG, or GIF)
            
        Returns:
            True if successful
        """
        thumbnail_path = Path(thumbnail_path)
        
        if not thumbnail_path.exists():
            raise UploadError(f"Thumbnail not found: {thumbnail_path}")
        
        youtube = self._get_youtube()
        
        media = MediaFileUpload(
            str(thumbnail_path),
            mimetype='image/*'
        )
        
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=media
        ).execute()
        
        return True
    
    def update_video(
        self,
        video_id: str,
        title: str = None,
        description: str = None,
        tags: List[str] = None,
        privacy_status: str = None
    ) -> Dict:
        """
        Update video metadata
        
        Args:
            video_id: YouTube video ID
            title: New title (optional)
            description: New description (optional)
            tags: New tags (optional)
            privacy_status: New privacy status (optional)
            
        Returns:
            Updated video resource
        """
        youtube = self._get_youtube()
        
        # Get current video data
        current = youtube.videos().list(
            part="snippet,status",
            id=video_id
        ).execute()
        
        if not current.get('items'):
            raise UploadError(f"Video not found: {video_id}")
        
        video = current['items'][0]
        
        # Build update body
        body = {
            "id": video_id,
            "snippet": video['snippet'],
            "status": video['status']
        }
        
        # Apply updates
        if title:
            body['snippet']['title'] = title[:100]
        if description:
            body['snippet']['description'] = description[:5000]
        if tags:
            body['snippet']['tags'] = tags[:500]
        if privacy_status:
            body['status']['privacyStatus'] = privacy_status
        
        # Execute update
        response = youtube.videos().update(
            part="snippet,status",
            body=body
        ).execute()
        
        return response
    
    def delete_video(self, video_id: str) -> bool:
        """
        Delete a video
        
        Args:
            video_id: YouTube video ID
            
        Returns:
            True if successful
        """
        youtube = self._get_youtube()
        youtube.videos().delete(id=video_id).execute()
        return True
    
    def get_video_status(self, video_id: str) -> Dict:
        """
        Get video status and processing info
        
        Args:
            video_id: YouTube video ID
            
        Returns:
            Video status information
        """
        youtube = self._get_youtube()
        
        response = youtube.videos().list(
            part="status,processingDetails,statistics",
            id=video_id
        ).execute()
        
        if not response.get('items'):
            return {"error": "Video not found"}
        
        video = response['items'][0]
        
        return {
            "id": video_id,
            "upload_status": video['status'].get('uploadStatus'),
            "privacy_status": video['status'].get('privacyStatus'),
            "publish_at": video['status'].get('publishAt'),
            "processing_status": video.get('processingDetails', {}).get('processingStatus'),
            "views": video.get('statistics', {}).get('viewCount', 0),
            "likes": video.get('statistics', {}).get('likeCount', 0),
            "comments": video.get('statistics', {}).get('commentCount', 0)
        }
    
    def add_to_playlist(self, video_id: str, playlist_id: str) -> str:
        """
        Add video to a playlist
        
        Args:
            video_id: YouTube video ID
            playlist_id: Playlist ID
            
        Returns:
            Playlist item ID
        """
        youtube = self._get_youtube()
        
        body = {
            "snippet": {
                "playlistId": playlist_id,
                "resourceId": {
                    "kind": "youtube#video",
                    "videoId": video_id
                }
            }
        }
        
        response = youtube.playlistItems().insert(
            part="snippet",
            body=body
        ).execute()
        
        return response['id']
    
    def create_playlist(
        self,
        title: str,
        description: str = "",
        privacy_status: str = "public"
    ) -> str:
        """
        Create a new playlist
        
        Args:
            title: Playlist title
            description: Playlist description
            privacy_status: Privacy status
            
        Returns:
            Playlist ID
        """
        youtube = self._get_youtube()
        
        body = {
            "snippet": {
                "title": title,
                "description": description
            },
            "status": {
                "privacyStatus": privacy_status
            }
        }
        
        response = youtube.playlists().insert(
            part="snippet,status",
            body=body
        ).execute()
        
        return response['id']
    
    def get_channel_info(self) -> Dict:
        """Get info about the authenticated channel"""
        return self.auth.get_account_info()
    
    def get_recent_uploads(self, max_results: int = 10) -> List[Dict]:
        """
        Get recent uploads from the channel
        
        Args:
            max_results: Maximum number of videos to return
            
        Returns:
            List of video info dictionaries
        """
        youtube = self._get_youtube()
        
        # Get uploads playlist ID
        channels = youtube.channels().list(
            part="contentDetails",
            mine=True
        ).execute()
        
        if not channels.get('items'):
            return []
        
        uploads_playlist = channels['items'][0]['contentDetails']['relatedPlaylists']['uploads']
        
        # Get videos from uploads playlist
        response = youtube.playlistItems().list(
            part="snippet,status",
            playlistId=uploads_playlist,
            maxResults=max_results
        ).execute()
        
        videos = []
        for item in response.get('items', []):
            snippet = item['snippet']
            videos.append({
                "id": snippet['resourceId']['videoId'],
                "title": snippet['title'],
                "description": snippet['description'][:200],
                "published_at": snippet['publishedAt'],
                "thumbnail": snippet['thumbnails'].get('medium', {}).get('url'),
                "privacy_status": item.get('status', {}).get('privacyStatus', 'unknown')
            })
        
        return videos
    
    def schedule_video(
        self,
        video_path: Path,
        metadata: VideoMetadata,
        schedule_time: datetime,
        thumbnail_path: Path = None
    ) -> UploadResult:
        """
        Upload and schedule a video for future publication
        
        Args:
            video_path: Path to video file
            metadata: Video metadata
            schedule_time: When to publish the video
            thumbnail_path: Optional thumbnail path
            
        Returns:
            UploadResult with scheduled status
        """
        # Validate schedule time is in the future
        if schedule_time <= datetime.utcnow():
            raise UploadError("Schedule time must be in the future")
        
        # Update metadata with schedule time
        metadata.scheduled_publish_time = schedule_time
        
        # Upload video
        return self.upload_video(
            video_path=video_path,
            metadata=metadata,
            thumbnail_path=thumbnail_path
        )
    
    def get_optimal_upload_times(self) -> List[str]:
        """
        Get optimal upload times based on configuration
        
        Returns:
            List of time strings (HH:MM format)
        """
        times_str = os.getenv('YOUTUBE_SCHEDULE_TIMES', '09:00,12:00,15:00,18:00,21:00')
        return [t.strip() for t in times_str.split(',')]
    
    def get_next_schedule_slot(self, base_date: datetime = None) -> datetime:
        """
        Get the next available schedule slot
        
        Args:
            base_date: Base date to calculate from (default: now)
            
        Returns:
            Next available datetime for scheduling
        """
        if base_date is None:
            base_date = datetime.utcnow()
        
        optimal_times = self.get_optimal_upload_times()
        
        for time_str in optimal_times:
            hour, minute = map(int, time_str.split(':'))
            candidate = base_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
            
            if candidate > datetime.utcnow() + timedelta(minutes=15):  # 15 min buffer
                return candidate
        
        # All times passed today, schedule for tomorrow's first slot
        hour, minute = map(int, optimal_times[0].split(':'))
        return (base_date + timedelta(days=1)).replace(
            hour=hour, minute=minute, second=0, microsecond=0
        )


# Convenience function for quick uploads
def quick_upload(
    video_path: str,
    title: str,
    description: str = "",
    tags: List[str] = None,
    thumbnail_path: str = None,
    privacy: str = "public"
) -> UploadResult:
    """
    Quick upload function for simple use cases
    
    Args:
        video_path: Path to video file
        title: Video title
        description: Video description
        tags: List of tags
        thumbnail_path: Optional thumbnail path
        privacy: Privacy status
        
    Returns:
        UploadResult object
    """
    uploader = YouTubeUploader()
    
    metadata = VideoMetadata(
        title=title,
        description=description,
        tags=tags or ["shorts", "gaming", "viral"],
        privacy_status=privacy
    )
    
    return uploader.upload_video(
        video_path=Path(video_path),
        metadata=metadata,
        thumbnail_path=Path(thumbnail_path) if thumbnail_path else None
    )
