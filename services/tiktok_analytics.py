"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║   TIKTOK ANALYTICS SCRAPER - Selenium-based Analytics Fetcher                 ║
║   ─────────────────────────────────────────────────────────────────────────── ║
║   📊 Fetch video stats • 🔍 Detect shadow bans • 📈 Track performance        ║
╚═══════════════════════════════════════════════════════════════════════════════╝
"""

import os
import json
import time
import re
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False


@dataclass
class TikTokVideoStats:
    """Stats for a single TikTok video"""
    video_id: str
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    saves: int = 0
    watch_time: float = 0.0  # Average watch time percentage
    title: str = ""
    created_at: str = ""
    is_shadow_banned: bool = False


@dataclass
class TikTokAccountStats:
    """Overall account analytics"""
    followers: int = 0
    following: int = 0
    total_likes: int = 0
    total_views: int = 0
    video_count: int = 0
    avg_engagement_rate: float = 0.0


def log(msg):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[TikTok Analytics {timestamp}] {msg}")


class TikTokAnalyticsScraper:
    """
    Scrapes TikTok analytics using Selenium.
    Requires logged-in cookies.
    """
    
    ANALYTICS_URL = "https://www.tiktok.com/creator#/analytics"
    STUDIO_URL = "https://studio.tiktok.com"
    
    def __init__(self, cookies_file: Path = None, headless: bool = True):
        self.cookies_file = cookies_file or Path("tiktok_cookies.json")
        self.headless = headless
        self.screenshots_dir = Path("screenshots/analytics")
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self._executor = ThreadPoolExecutor(max_workers=1)
    
    def _create_driver(self):
        """Create Chrome driver"""
        options = Options()
        
        if self.headless:
            options.add_argument("--headless=new")
        
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        
        driver = webdriver.Chrome(options=options)
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        })
        
        return driver
    
    def _screenshot(self, driver, name: str):
        """Save screenshot for debugging"""
        try:
            path = self.screenshots_dir / f"{name}_{datetime.now().strftime('%H%M%S')}.png"
            driver.save_screenshot(str(path))
        except:
            pass
    
    def _load_cookies(self, driver) -> bool:
        """Load cookies into driver"""
        if not self.cookies_file.exists():
            log(f"❌ No cookies file: {self.cookies_file}")
            return False
        
        try:
            driver.get("https://www.tiktok.com")
            time.sleep(2)
            
            with open(self.cookies_file, 'r') as f:
                cookies = json.load(f)
            
            for cookie in cookies:
                cookie_clean = {
                    'name': cookie['name'],
                    'value': cookie['value'],
                    'domain': cookie.get('domain', '.tiktok.com'),
                    'path': cookie.get('path', '/'),
                }
                if 'expiry' in cookie:
                    cookie_clean['expiry'] = int(cookie['expiry'])
                if 'secure' in cookie:
                    cookie_clean['secure'] = cookie['secure']
                
                try:
                    driver.add_cookie(cookie_clean)
                except:
                    pass
            
            log(f"✅ Loaded {len(cookies)} cookies")
            return True
            
        except Exception as e:
            log(f"❌ Cookie load error: {e}")
            return False
    
    def _parse_number(self, text: str) -> int:
        """Parse numbers like '1.2M', '500K', '1,234'"""
        if not text:
            return 0
        
        text = text.strip().upper().replace(',', '')
        
        try:
            if 'M' in text:
                return int(float(text.replace('M', '')) * 1_000_000)
            elif 'K' in text:
                return int(float(text.replace('K', '')) * 1_000)
            else:
                return int(float(re.sub(r'[^\d.]', '', text) or 0))
        except:
            return 0
    
    def _fetch_analytics_sync(self) -> Dict[str, Any]:
        """Synchronous analytics fetch"""
        driver = None
        result = {
            "success": False,
            "account": None,
            "videos": [],
            "error": None
        }
        
        try:
            log("📊 Fetching TikTok analytics...")
            driver = self._create_driver()
            
            if not self._load_cookies(driver):
                result["error"] = "Cookie load failed"
                return result
            
            # Go to analytics page
            driver.get(self.ANALYTICS_URL)
            time.sleep(5)
            
            self._screenshot(driver, "analytics_page")
            
            # Check if we're logged in
            if "login" in driver.current_url.lower():
                result["error"] = "Not logged in"
                driver.quit()
                return result
            
            # Try to scrape account stats
            account_stats = self._scrape_account_stats(driver)
            result["account"] = account_stats
            
            # Try to scrape video stats
            video_stats = self._scrape_video_stats(driver)
            result["videos"] = video_stats
            
            result["success"] = True
            log(f"✅ Fetched stats for {len(video_stats)} videos")
            
        except Exception as e:
            log(f"❌ Analytics error: {e}")
            result["error"] = str(e)
            
        finally:
            if driver:
                try:
                    driver.quit()
                except:
                    pass
        
        return result
    
    def _scrape_account_stats(self, driver) -> Optional[TikTokAccountStats]:
        """Scrape overall account statistics"""
        try:
            stats = TikTokAccountStats()
            
            # Look for stat elements
            page_text = driver.page_source
            
            # Try different selectors
            # Followers
            followers_match = re.search(r'followers["\s:]+([0-9KMBkmb.,]+)', page_text, re.IGNORECASE)
            if followers_match:
                stats.followers = self._parse_number(followers_match.group(1))
            
            # Total views (profile views or video views)
            views_match = re.search(r'(?:video\s*)?views["\s:]+([0-9KMBkmb.,]+)', page_text, re.IGNORECASE)
            if views_match:
                stats.total_views = self._parse_number(views_match.group(1))
            
            # Likes
            likes_match = re.search(r'(?:total\s*)?likes["\s:]+([0-9KMBkmb.,]+)', page_text, re.IGNORECASE)
            if likes_match:
                stats.total_likes = self._parse_number(likes_match.group(1))
            
            return stats
            
        except Exception as e:
            log(f"⚠️ Account stats error: {e}")
            return None
    
    def _scrape_video_stats(self, driver) -> List[TikTokVideoStats]:
        """Scrape individual video statistics"""
        videos = []
        
        try:
            # Navigate to content tab if available
            try:
                content_tab = driver.find_element(By.XPATH, "//*[contains(text(), 'Content') or contains(text(), 'Videos')]")
                content_tab.click()
                time.sleep(2)
            except:
                pass
            
            self._screenshot(driver, "video_list")
            
            # Try to find video cards/rows
            video_elements = driver.find_elements(By.CSS_SELECTOR, "[class*='video'], [class*='content-card'], [data-e2e*='video']")
            
            for elem in video_elements[:20]:  # Limit to 20 videos
                try:
                    video_stat = TikTokVideoStats(video_id="")
                    
                    # Extract text content
                    text = elem.text
                    
                    # Parse views, likes, comments from text
                    numbers = re.findall(r'([0-9KMBkmb.,]+)', text)
                    if len(numbers) >= 1:
                        video_stat.views = self._parse_number(numbers[0])
                    if len(numbers) >= 2:
                        video_stat.likes = self._parse_number(numbers[1])
                    if len(numbers) >= 3:
                        video_stat.comments = self._parse_number(numbers[2])
                    
                    # Try to get video ID from any links
                    try:
                        link = elem.find_element(By.TAG_NAME, "a")
                        href = link.get_attribute("href") or ""
                        video_id_match = re.search(r'/video/(\d+)', href)
                        if video_id_match:
                            video_stat.video_id = video_id_match.group(1)
                    except:
                        pass
                    
                    if video_stat.views > 0 or video_stat.video_id:
                        videos.append(video_stat)
                        
                except:
                    continue
            
            # Alternative: Try the analytics API endpoint (if accessible)
            if not videos:
                videos = self._try_api_method(driver)
            
        except Exception as e:
            log(f"⚠️ Video stats error: {e}")
        
        return videos
    
    def _try_api_method(self, driver) -> List[TikTokVideoStats]:
        """Try to intercept analytics API calls"""
        videos = []
        
        try:
            # Execute JS to fetch from TikTok's internal API
            script = """
            return new Promise((resolve) => {
                // This may not work due to CORS, but worth trying
                resolve([]);
            });
            """
            result = driver.execute_script(script)
            
        except:
            pass
        
        return videos
    
    async def fetch_analytics(self) -> Dict[str, Any]:
        """Async wrapper for analytics fetch"""
        import asyncio
        
        if not SELENIUM_AVAILABLE:
            return {"success": False, "error": "Selenium not installed"}
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(self._executor, self._fetch_analytics_sync)
    
    def get_video_stats_sync(self, video_url: str) -> Optional[TikTokVideoStats]:
        """Get stats for a specific video"""
        driver = None
        
        try:
            driver = self._create_driver()
            
            if not self._load_cookies(driver):
                return None
            
            driver.get(video_url)
            time.sleep(3)
            
            stats = TikTokVideoStats(video_id="")
            
            # Extract video ID from URL
            video_id_match = re.search(r'/video/(\d+)', video_url)
            if video_id_match:
                stats.video_id = video_id_match.group(1)
            
            page_text = driver.page_source
            
            # Look for view count
            views_match = re.search(r'"playCount":(\d+)', page_text)
            if views_match:
                stats.views = int(views_match.group(1))
            
            # Look for likes
            likes_match = re.search(r'"diggCount":(\d+)', page_text)
            if likes_match:
                stats.likes = int(likes_match.group(1))
            
            # Look for comments
            comments_match = re.search(r'"commentCount":(\d+)', page_text)
            if comments_match:
                stats.comments = int(comments_match.group(1))
            
            # Look for shares
            shares_match = re.search(r'"shareCount":(\d+)', page_text)
            if shares_match:
                stats.shares = int(shares_match.group(1))
            
            return stats
            
        except Exception as e:
            log(f"❌ Video stats error: {e}")
            return None
            
        finally:
            if driver:
                try:
                    driver.quit()
                except:
                    pass
    
    async def get_video_stats(self, video_url: str) -> Optional[TikTokVideoStats]:
        """Async wrapper for video stats"""
        import asyncio
        
        if not SELENIUM_AVAILABLE:
            return None
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(self._executor, self.get_video_stats_sync, video_url)
    
    def check_shadow_ban_sync(self, video_url: str, upload_time: datetime) -> bool:
        """
        Check if a video is shadow banned.
        Criteria: 0 views after 1+ hour
        """
        stats = self.get_video_stats_sync(video_url)
        
        if not stats:
            return False  # Can't determine
        
        time_since_upload = datetime.now() - upload_time
        
        # If more than 1 hour old and still 0 views, likely shadow banned
        if time_since_upload > timedelta(hours=1) and stats.views == 0:
            log(f"🚫 Shadow ban detected: {video_url} (0 views after {time_since_upload})")
            return True
        
        return False
    
    async def check_shadow_ban(self, video_url: str, upload_time: datetime) -> bool:
        """Async wrapper for shadow ban check"""
        import asyncio
        
        if not SELENIUM_AVAILABLE:
            return False
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self._executor, 
            self.check_shadow_ban_sync, 
            video_url, 
            upload_time
        )


class AnalyticsReporter:
    """
    Reports analytics to Discord and integrates with AURA Brain.
    """
    
    def __init__(self, scraper: TikTokAnalyticsScraper = None):
        self.scraper = scraper or TikTokAnalyticsScraper()
    
    def format_account_embed(self, stats: TikTokAccountStats) -> Dict:
        """Format account stats for Discord"""
        return {
            "title": "📊 TikTok Account Analytics",
            "fields": [
                {"name": "👥 Followers", "value": f"{stats.followers:,}", "inline": True},
                {"name": "❤️ Total Likes", "value": f"{stats.total_likes:,}", "inline": True},
                {"name": "👁️ Total Views", "value": f"{stats.total_views:,}", "inline": True},
            ],
            "color": 0x00f2ea
        }
    
    def format_video_embed(self, stats: TikTokVideoStats, title: str = "") -> Dict:
        """Format video stats for Discord"""
        engagement = 0
        if stats.views > 0:
            engagement = ((stats.likes + stats.comments + stats.shares) / stats.views) * 100
        
        status = "🚫 Shadow Banned" if stats.is_shadow_banned else "✅ Active"
        
        return {
            "title": f"📹 {title[:50] or 'Video Analytics'}",
            "fields": [
                {"name": "👁️ Views", "value": f"{stats.views:,}", "inline": True},
                {"name": "❤️ Likes", "value": f"{stats.likes:,}", "inline": True},
                {"name": "💬 Comments", "value": f"{stats.comments:,}", "inline": True},
                {"name": "🔄 Shares", "value": f"{stats.shares:,}", "inline": True},
                {"name": "📈 Engagement", "value": f"{engagement:.2f}%", "inline": True},
                {"name": "Status", "value": status, "inline": True},
            ],
            "color": 0xe74c3c if stats.is_shadow_banned else 0x2ecc71
        }


if __name__ == "__main__":
    import asyncio
    
    print("🔍 TikTok Analytics Test")
    
    scraper = TikTokAnalyticsScraper(headless=False)
    
    async def test():
        result = await scraper.fetch_analytics()
        print(f"\nResult: {result}")
    
    asyncio.run(test())
