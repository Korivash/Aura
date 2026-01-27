"""
YouTube Integration Module
"""

from .uploader import YouTubeUploader, UploadResult, UploadError, VideoMetadata
from .auth import YouTubeAuth

__all__ = [
    'YouTubeUploader',
    'YouTubeAuth',
    'UploadResult',
    'UploadError',
    'VideoMetadata'
]
