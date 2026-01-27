"""
Database management for tracking processed clips
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict, field
import threading


@dataclass
class ClipRecord:
    """Record for a processed clip"""
    clip_id: str
    streamer: str
    streamer_id: str
    title: str
    clip_url: str
    video_url: str
    thumbnail_url: str
    view_count: int
    duration: float
    game_id: str
    game_name: str
    created_at: str  # Twitch timestamp
    discovered_at: str  # When we found it
    processed_at: Optional[str] = None  # When we processed it
    status: str = "discovered"  # discovered, downloaded, processed, uploaded, failed
    
    # Source tracking (twitch, reddit, viral)
    source: str = "twitch"
    category: str = "gaming"
    
    # Processing results
    raw_file_path: Optional[str] = None
    short_file_path: Optional[str] = None
    thumbnail_file_path: Optional[str] = None
    
    # AI analysis results
    ai_analysis: Optional[Dict[str, Any]] = None
    
    # Error tracking
    error_message: Optional[str] = None
    retry_count: int = 0
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict) -> "ClipRecord":
        """Create from dictionary, handling missing fields"""
        # Get all field names from the dataclass
        import dataclasses
        field_names = {f.name for f in dataclasses.fields(cls)}
        
        # Filter data to only include valid fields
        filtered_data = {k: v for k, v in data.items() if k in field_names}
        
        # Add defaults for new fields if missing
        if 'source' not in filtered_data:
            filtered_data['source'] = 'twitch'
        if 'category' not in filtered_data:
            filtered_data['category'] = 'gaming'
        
        return cls(**filtered_data)


class ClipsDatabase:
    """
    JSON-based database for tracking clips
    Thread-safe with file locking
    """
    
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._ensure_db_exists()
    
    def _ensure_db_exists(self):
        """Ensure database file exists with initial structure"""
        if not self.db_path.exists():
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._save_data({
                "metadata": {
                    "version": "1.0",
                    "created_at": datetime.now().isoformat(),
                    "last_updated": datetime.now().isoformat(),
                    "total_clips": 0,
                    "total_shorts": 0
                },
                "clips": {}
            })
    
    def _load_data(self) -> Dict:
        """Load database from file"""
        try:
            with open(self.db_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return {
                "metadata": {
                    "version": "1.0",
                    "created_at": datetime.now().isoformat(),
                    "last_updated": datetime.now().isoformat(),
                    "total_clips": 0,
                    "total_shorts": 0
                },
                "clips": {}
            }
    
    def _save_data(self, data: Dict):
        """Save database to file"""
        data["metadata"]["last_updated"] = datetime.now().isoformat()
        with open(self.db_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def clip_exists(self, clip_id: str) -> bool:
        """Check if a clip is already in the database"""
        with self._lock:
            data = self._load_data()
            return clip_id in data["clips"]
    
    def get_clip(self, clip_id: str) -> Optional[ClipRecord]:
        """Get a clip record by ID"""
        with self._lock:
            data = self._load_data()
            clip_data = data["clips"].get(clip_id)
            if clip_data:
                return ClipRecord.from_dict(clip_data)
            return None
    
    def add_clip(self, record: ClipRecord) -> bool:
        """Add a new clip record"""
        with self._lock:
            data = self._load_data()
            if record.clip_id in data["clips"]:
                return False
            
            data["clips"][record.clip_id] = record.to_dict()
            data["metadata"]["total_clips"] += 1
            self._save_data(data)
            return True
    
    def update_clip(self, record: ClipRecord) -> bool:
        """Update an existing clip record"""
        with self._lock:
            data = self._load_data()
            if record.clip_id not in data["clips"]:
                return False
            
            # Track shorts count
            old_status = data["clips"][record.clip_id].get("status")
            if old_status != "processed" and record.status == "processed":
                data["metadata"]["total_shorts"] += 1
            
            data["clips"][record.clip_id] = record.to_dict()
            self._save_data(data)
            return True
    
    def upsert_clip(self, record: ClipRecord):
        """Insert or update a clip record"""
        if not self.clip_exists(record.clip_id):
            self.add_clip(record)
        else:
            self.update_clip(record)
    
    def get_clips_by_status(self, status: str) -> List[ClipRecord]:
        """Get all clips with a specific status"""
        with self._lock:
            data = self._load_data()
            return [
                ClipRecord.from_dict(clip_data)
                for clip_data in data["clips"].values()
                if clip_data.get("status") == status
            ]
    
    def get_pending_clips(self) -> List[ClipRecord]:
        """Get clips that need processing (downloaded but not processed)"""
        return self.get_clips_by_status("downloaded")
    
    def get_failed_clips(self, max_retries: int = 3) -> List[ClipRecord]:
        """Get failed clips that can be retried"""
        with self._lock:
            data = self._load_data()
            return [
                ClipRecord.from_dict(clip_data)
                for clip_data in data["clips"].values()
                if clip_data.get("status") == "failed" 
                and clip_data.get("retry_count", 0) < max_retries
            ]
    
    def get_recent_clips(self, limit: int = 100) -> List[ClipRecord]:
        """Get most recently discovered clips"""
        with self._lock:
            data = self._load_data()
            clips = [
                ClipRecord.from_dict(clip_data)
                for clip_data in data["clips"].values()
            ]
            # Sort by discovered_at descending
            clips.sort(key=lambda c: c.discovered_at, reverse=True)
            return clips[:limit]
    
    def get_stats(self) -> Dict:
        """Get database statistics"""
        with self._lock:
            data = self._load_data()
            
            status_counts = {}
            for clip_data in data["clips"].values():
                status = clip_data.get("status", "unknown")
                status_counts[status] = status_counts.get(status, 0) + 1
            
            return {
                "total_clips": data["metadata"]["total_clips"],
                "total_shorts": data["metadata"]["total_shorts"],
                "last_updated": data["metadata"]["last_updated"],
                "status_breakdown": status_counts
            }
    
    def get_processed_clip_ids(self) -> set:
        """Get set of all processed clip IDs for quick duplicate checking"""
        with self._lock:
            data = self._load_data()
            return set(data["clips"].keys())
    
    def mark_clip_failed(self, clip_id: str, error_message: str):
        """Mark a clip as failed with error message"""
        record = self.get_clip(clip_id)
        if record:
            record.status = "failed"
            record.error_message = error_message
            record.retry_count += 1
            self.update_clip(record)
    
    def mark_clip_downloaded(self, clip_id: str, raw_file_path: str):
        """Mark a clip as downloaded"""
        record = self.get_clip(clip_id)
        if record:
            record.status = "downloaded"
            record.raw_file_path = raw_file_path
            self.update_clip(record)
    
    def mark_clip_processed(
        self, 
        clip_id: str, 
        short_file_path: str,
        thumbnail_file_path: Optional[str] = None,
        ai_analysis: Optional[Dict] = None
    ):
        """Mark a clip as fully processed"""
        record = self.get_clip(clip_id)
        if record:
            record.status = "processed"
            record.processed_at = datetime.now().isoformat()
            record.short_file_path = short_file_path
            if thumbnail_file_path:
                record.thumbnail_file_path = thumbnail_file_path
            if ai_analysis:
                record.ai_analysis = ai_analysis
            self.update_clip(record)
