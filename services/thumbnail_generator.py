"""
Thumbnail Generator - Disabled (Uses YouTube Auto-Thumbnails)

YouTube automatically generates 3 thumbnail options for Shorts,
which are often better than custom thumbnails for the algorithm.

This module is a stub that skips thumbnail generation.
"""

from pathlib import Path
from typing import Optional
from dataclasses import dataclass


@dataclass
class ThumbnailResult:
    path: Optional[Path]
    method: str
    prompt_used: Optional[str] = None


class AIThumbnailGenerator:
    """
    Stub thumbnail generator - skips generation.
    YouTube auto-generates thumbnails for Shorts which perform well.
    """
    
    def __init__(self, output_dir: str = "clips/thumbnails"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        print("📷 Thumbnails: Using YouTube auto-generation (best for Shorts)")
    
    def generate_thumbnail(
        self,
        clip_id: str,
        title: str,
        category: str = "default",
        description: str = None,
        source_frame: Path = None,
        use_ai: bool = True
    ) -> ThumbnailResult:
        """
        Skip thumbnail generation - let YouTube handle it.
        
        YouTube's auto-thumbnails are:
        - Algorithm-optimized
        - A/B tested automatically  
        - Often perform better than custom thumbnails for Shorts
        """
        # Return None path so upload skips thumbnail
        return ThumbnailResult(
            path=None,
            method="youtube_auto",
            prompt_used=None
        )


if __name__ == "__main__":
    print("📷 Thumbnail generation disabled - YouTube will auto-generate")
    gen = AIThumbnailGenerator()
    result = gen.generate_thumbnail("test", "Test Title", "gaming")
    print(f"Result: {result.method} (path={result.path})")
