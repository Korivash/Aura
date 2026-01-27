"""
Twitch API client for discovering viral clips
"""

import requests
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Generator
from dataclasses import dataclass
import time


@dataclass
class TwitchClip:
    """Represents a Twitch clip"""
    id: str
    url: str
    embed_url: str
    broadcaster_id: str
    broadcaster_name: str
    creator_id: str
    creator_name: str
    video_id: str
    game_id: str
    language: str
    title: str
    view_count: int
    created_at: str
    thumbnail_url: str
    duration: float
    vod_offset: Optional[int] = None
    
    @classmethod
    def from_api_response(cls, data: Dict) -> "TwitchClip":
        """Create from Twitch API response"""
        return cls(
            id=data["id"],
            url=data["url"],
            embed_url=data["embed_url"],
            broadcaster_id=data["broadcaster_id"],
            broadcaster_name=data["broadcaster_name"],
            creator_id=data["creator_id"],
            creator_name=data["creator_name"],
            video_id=data.get("video_id", ""),
            game_id=data.get("game_id", ""),
            language=data.get("language", "en"),
            title=data["title"],
            view_count=data["view_count"],
            created_at=data["created_at"],
            thumbnail_url=data["thumbnail_url"],
            duration=data["duration"],
            vod_offset=data.get("vod_offset")
        )
    
    def get_download_url(self) -> str:
        """
        Extract the actual video URL from the thumbnail URL
        Twitch stores clips at predictable URLs based on the thumbnail
        """
        # Thumbnail format: https://clips-media-assets2.twitch.tv/AT-cm%7C{ID}-preview-480x272.jpg
        # Video format: https://clips-media-assets2.twitch.tv/AT-cm%7C{ID}.mp4
        if "-preview-" in self.thumbnail_url:
            return self.thumbnail_url.split("-preview-")[0] + ".mp4"
        return self.url  # Fallback to clip page URL


class TwitchAPIError(Exception):
    """Custom exception for Twitch API errors"""
    pass


class TwitchClient:
    """
    Twitch API client for discovering viral clips
    """
    
    BASE_URL = "https://api.twitch.tv/helix"
    AUTH_URL = "https://id.twitch.tv/oauth2/token"
    
    def __init__(self, client_id: str, client_secret: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self._access_token: Optional[str] = None
        self._token_expires_at: Optional[datetime] = None
        self._session = requests.Session()
    
    def _get_access_token(self) -> str:
        """Get or refresh OAuth access token"""
        # Return cached token if still valid
        if self._access_token and self._token_expires_at:
            if datetime.now() < self._token_expires_at - timedelta(minutes=5):
                return self._access_token
        
        # Request new token
        response = self._session.post(
            self.AUTH_URL,
            params={
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "grant_type": "client_credentials"
            }
        )
        
        if response.status_code != 200:
            raise TwitchAPIError(f"Failed to get access token: {response.text}")
        
        data = response.json()
        self._access_token = data["access_token"]
        self._token_expires_at = datetime.now() + timedelta(seconds=data["expires_in"])
        
        return self._access_token
    
    def _make_request(self, endpoint: str, params: Dict = None) -> Dict:
        """Make authenticated request to Twitch API"""
        token = self._get_access_token()
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Client-Id": self.client_id
        }
        
        url = f"{self.BASE_URL}/{endpoint}"
        response = self._session.get(url, headers=headers, params=params)
        
        if response.status_code == 401:
            # Token expired, refresh and retry
            self._access_token = None
            token = self._get_access_token()
            headers["Authorization"] = f"Bearer {token}"
            response = self._session.get(url, headers=headers, params=params)
        
        if response.status_code != 200:
            raise TwitchAPIError(f"API request failed: {response.status_code} - {response.text}")
        
        return response.json()
    
    def get_top_games(self, limit: int = 20) -> List[Dict]:
        """Get current top games on Twitch"""
        data = self._make_request("games/top", {"first": limit})
        return data.get("data", [])
    
    def get_game_info(self, game_id: str = None, name: str = None) -> Optional[Dict]:
        """Get game information by ID or name"""
        params = {}
        if game_id:
            params["id"] = game_id
        elif name:
            params["name"] = name
        else:
            return None
        
        data = self._make_request("games", params)
        games = data.get("data", [])
        return games[0] if games else None
    
    def get_clips_by_game(
        self,
        game_id: str,
        first: int = 20,
        started_at: datetime = None,
        ended_at: datetime = None,
        cursor: str = None
    ) -> tuple[List[TwitchClip], Optional[str]]:
        """
        Get clips for a specific game
        
        Args:
            game_id: Twitch game ID
            first: Number of clips to return (max 100)
            started_at: Filter clips created after this time
            ended_at: Filter clips created before this time
            cursor: Pagination cursor
            
        Returns:
            Tuple of (clips list, next page cursor)
        """
        params = {
            "game_id": game_id,
            "first": min(first, 100)
        }
        
        if started_at:
            params["started_at"] = started_at.isoformat() + "Z"
        if ended_at:
            params["ended_at"] = ended_at.isoformat() + "Z"
        if cursor:
            params["after"] = cursor
        
        data = self._make_request("clips", params)
        
        clips = [TwitchClip.from_api_response(clip) for clip in data.get("data", [])]
        next_cursor = data.get("pagination", {}).get("cursor")
        
        return clips, next_cursor
    
    def get_clips_by_broadcaster(
        self,
        broadcaster_id: str,
        first: int = 20,
        started_at: datetime = None,
        ended_at: datetime = None,
        cursor: str = None
    ) -> tuple[List[TwitchClip], Optional[str]]:
        """
        Get clips for a specific broadcaster/streamer
        
        Args:
            broadcaster_id: Twitch user ID
            first: Number of clips to return (max 100)
            started_at: Filter clips created after this time
            ended_at: Filter clips created before this time
            cursor: Pagination cursor
            
        Returns:
            Tuple of (clips list, next page cursor)
        """
        params = {
            "broadcaster_id": broadcaster_id,
            "first": min(first, 100)
        }
        
        if started_at:
            params["started_at"] = started_at.isoformat() + "Z"
        if ended_at:
            params["ended_at"] = ended_at.isoformat() + "Z"
        if cursor:
            params["after"] = cursor
        
        data = self._make_request("clips", params)
        
        clips = [TwitchClip.from_api_response(clip) for clip in data.get("data", [])]
        next_cursor = data.get("pagination", {}).get("cursor")
        
        return clips, next_cursor
    
    def get_user_by_login(self, login: str) -> Optional[Dict]:
        """Get user info by login name"""
        data = self._make_request("users", {"login": login})
        users = data.get("data", [])
        return users[0] if users else None
    
    def get_trending_clips(
        self,
        game_ids: List[str] = None,
        min_views: int = 1000,
        hours_back: int = 24,
        limit: int = 50
    ) -> Generator[TwitchClip, None, None]:
        """
        Discover trending clips across games
        
        Args:
            game_ids: List of game IDs to search (None = top games)
            min_views: Minimum view count filter
            hours_back: How far back to look for clips
            limit: Maximum clips to return per game
            
        Yields:
            TwitchClip objects sorted by view count
        """
        # If no game IDs specified, use top games
        if not game_ids:
            top_games = self.get_top_games(10)
            game_ids = [game["id"] for game in top_games]
        
        started_at = datetime.utcnow() - timedelta(hours=hours_back)
        all_clips = []
        
        for game_id in game_ids:
            try:
                clips, _ = self.get_clips_by_game(
                    game_id=game_id,
                    first=limit,
                    started_at=started_at
                )
                
                # Filter by minimum views
                viral_clips = [c for c in clips if c.view_count >= min_views]
                all_clips.extend(viral_clips)
                
                # Rate limiting - be nice to Twitch API
                time.sleep(0.1)
                
            except TwitchAPIError as e:
                # Log error but continue with other games
                print(f"Error fetching clips for game {game_id}: {e}")
                continue
        
        # Sort by view count (most viral first)
        all_clips.sort(key=lambda c: c.view_count, reverse=True)
        
        for clip in all_clips:
            yield clip
    
    def search_channels(self, query: str, first: int = 20) -> List[Dict]:
        """Search for channels by name"""
        data = self._make_request("search/channels", {
            "query": query,
            "first": first,
            "live_only": False
        })
        return data.get("data", [])
