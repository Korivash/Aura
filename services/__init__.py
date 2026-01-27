from .twitch_client import TwitchClient, TwitchClip, TwitchAPIError
from .downloader import ClipDownloader, DownloadError
from .ai_analyzer import GeminiAnalyzer, AIAnalysisResult
from .video_processor import VideoProcessor, VideoProcessingError

# New in v5.1
try:
    from .copyright_scanner import CopyrightScanner, ContentModerator, ContentSafetyResult
except ImportError:
    CopyrightScanner = None
    ContentModerator = None
    ContentSafetyResult = None

try:
    from .tiktok_uploader import TikTokUploader, TikTokManager, TikTokUploadResult
except ImportError:
    TikTokUploader = None
    TikTokManager = None
    TikTokUploadResult = None

__all__ = [
    "TwitchClient", "TwitchClip", "TwitchAPIError",
    "ClipDownloader", "DownloadError",
    "GeminiAnalyzer", "AIAnalysisResult",
    "VideoProcessor", "VideoProcessingError",
    "CopyrightScanner", "ContentModerator", "ContentSafetyResult",
    "TikTokUploader", "TikTokManager", "TikTokUploadResult"
]
