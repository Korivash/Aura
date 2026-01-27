"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║   YOUTUBE SHORTS UPLOADER - Selenium Automation                               ║
║   ─────────────────────────────────────────────────────────────────────────── ║
║   Cookie-based login • YouTube Studio upload • Auto visibility                ║
╚═══════════════════════════════════════════════════════════════════════════════╝
"""

import os
import json
import time
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False


@dataclass
class YouTubeUploadResult:
    success: bool
    video_id: Optional[str] = None
    video_url: Optional[str] = None
    error: Optional[str] = None


def log(msg):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[YouTube {timestamp}] {msg}")


class YouTubeShortsUploader:
    """
    YouTube Shorts uploader using Selenium + cookies.
    Similar approach to TikTok uploader.
    """
    
    UPLOAD_URL = "https://studio.youtube.com/channel/UC/videos/upload"
    YOUTUBE_URL = "https://www.youtube.com"
    STUDIO_URL = "https://studio.youtube.com"
    
    def __init__(self, cookies_file: Path = None, headless: bool = True):
        self.cookies_file = cookies_file or Path("youtube_cookies.json")
        self.headless = headless
        self.screenshots_dir = Path("screenshots/youtube")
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
        options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        
        # Disable automation flags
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
            log(f"📸 Screenshot: {path.name}")
        except:
            pass
    
    def save_cookies_from_browser(self, driver) -> bool:
        """Save cookies after manual login"""
        try:
            cookies = driver.get_cookies()
            with open(self.cookies_file, 'w') as f:
                json.dump(cookies, f, indent=2)
            log(f"✅ Saved: {self.cookies_file}")
            return True
        except Exception as e:
            log(f"❌ Cookie save error: {e}")
            return False
    
    def _load_cookies(self, driver) -> bool:
        """Load cookies into driver"""
        if not self.cookies_file.exists():
            log(f"❌ No cookies file: {self.cookies_file}")
            return False
        
        try:
            # First go to YouTube to set domain
            driver.get(self.YOUTUBE_URL)
            time.sleep(2)
            
            with open(self.cookies_file, 'r') as f:
                cookies = json.load(f)
            
            for cookie in cookies:
                # Clean up cookie for Selenium
                cookie_clean = {
                    'name': cookie['name'],
                    'value': cookie['value'],
                    'domain': cookie.get('domain', '.youtube.com'),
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
    
    def check_cookies_valid(self) -> bool:
        """Check if cookies exist and are recent"""
        if not self.cookies_file.exists():
            return False
        
        try:
            # Check file age (less than 7 days)
            age = time.time() - self.cookies_file.stat().st_mtime
            if age > 7 * 24 * 3600:
                log("⚠️ Cookies older than 7 days")
                return False
            return True
        except:
            return False
    
    def interactive_login(self) -> bool:
        """Open browser for manual login"""
        if not SELENIUM_AVAILABLE:
            log("❌ Selenium not installed")
            return False
        
        log("🌐 Opening browser for YouTube login...")
        log("📝 Please log in manually, then press Enter here")
        
        driver = self._create_driver()
        driver.get("https://accounts.google.com/signin")
        
        input("\n>>> Press Enter after logging in to YouTube... ")
        
        # Navigate to YouTube to get those cookies
        driver.get(self.YOUTUBE_URL)
        time.sleep(3)
        
        success = self.save_cookies_from_browser(driver)
        driver.quit()
        
        return success
    
    def _wait_for_upload_ready(self, driver, timeout=60) -> bool:
        """Wait for upload page to be ready"""
        log("Waiting for upload page...")
        start = time.time()
        
        while time.time() - start < timeout:
            try:
                # Look for file input or upload button
                file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
                if file_inputs:
                    log("✅ Upload page ready")
                    return True
                
                # Check for "SELECT FILES" button
                page_text = driver.page_source.lower()
                if 'select files' in page_text or 'upload' in page_text:
                    # Try to find the actual upload input
                    time.sleep(2)
                    file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
                    if file_inputs:
                        return True
                
            except:
                pass
            
            time.sleep(2)
        
        return False
    
    def _upload_file(self, driver, video_path: Path) -> bool:
        """Upload video file"""
        log(f"Uploading: {video_path.name}")
        
        try:
            # Find file input
            file_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
            file_input.send_keys(str(video_path.absolute()))
            log("✅ File selected")
            return True
        except Exception as e:
            log(f"❌ File upload error: {e}")
            return False
    
    def _wait_for_processing(self, driver, timeout=300) -> bool:
        """Wait for video to process"""
        log("Waiting for video processing...")
        start = time.time()
        
        while time.time() - start < timeout:
            try:
                page_text = driver.page_source.lower()
                
                # Success indicators
                if 'processing complete' in page_text or 'checks complete' in page_text:
                    log("✅ Processing complete")
                    return True
                
                # Look for the "Next" button becoming enabled
                next_buttons = driver.find_elements(By.XPATH, "//button[contains(text(), 'Next')]")
                for btn in next_buttons:
                    if btn.is_enabled() and btn.is_displayed():
                        log("✅ Ready to proceed")
                        return True
                
                # Check for errors
                if 'error' in page_text and 'upload' in page_text:
                    log("❌ Upload error detected")
                    return False
                    
            except:
                pass
            
            time.sleep(5)
        
        log("⚠️ Processing timeout")
        return False
    
    def _enter_details(self, driver, title: str, description: str) -> bool:
        """Enter video title and description"""
        log(f"Entering title: {title[:50]}...")
        
        try:
            # Find title input
            title_input = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "textbox, input[aria-label*='title' i], #textbox"))
            )
            title_input.clear()
            title_input.send_keys(title)
            log("✅ Title entered")
            
            # Find description (usually second textbox)
            desc_inputs = driver.find_elements(By.CSS_SELECTOR, "textbox, textarea")
            if len(desc_inputs) > 1:
                desc_inputs[1].clear()
                desc_inputs[1].send_keys(description)
                log("✅ Description entered")
            
            return True
            
        except Exception as e:
            log(f"⚠️ Details entry error: {e}")
            # Try alternative method
            try:
                driver.execute_script('''
                    var inputs = document.querySelectorAll('div[contenteditable="true"], textbox');
                    if (inputs[0]) {
                        inputs[0].textContent = arguments[0];
                    }
                    if (inputs[1]) {
                        inputs[1].textContent = arguments[1];
                    }
                ''', title, description)
                return True
            except:
                return False
    
    def _set_as_short(self, driver) -> bool:
        """Mark video as a Short if option available"""
        try:
            # Look for "Short" option
            page_text = driver.page_source.lower()
            if 'short' in page_text:
                short_options = driver.find_elements(By.XPATH, "//*[contains(text(), 'Short')]")
                for opt in short_options:
                    if opt.is_displayed():
                        opt.click()
                        log("✅ Marked as Short")
                        return True
        except:
            pass
        return False
    
    def _set_visibility_public(self, driver) -> bool:
        """Set video visibility to Public"""
        log("Setting visibility to Public...")
        
        try:
            # Look for visibility section
            # Usually need to click through Next buttons first
            
            # Click through dialog steps
            for _ in range(3):
                try:
                    next_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Next')]")
                    if next_btn.is_enabled():
                        next_btn.click()
                        time.sleep(2)
                except:
                    break
            
            # Now look for Public radio button
            public_options = driver.find_elements(By.XPATH, 
                "//*[contains(text(), 'Public')]//ancestor::div[contains(@class, 'radio') or @role='radio']")
            
            for opt in public_options:
                if opt.is_displayed():
                    opt.click()
                    log("✅ Set to Public")
                    return True
            
            # Alternative: find radio by name/id
            radios = driver.find_elements(By.CSS_SELECTOR, "input[type='radio'], div[role='radio']")
            for radio in radios:
                label = radio.find_element(By.XPATH, "./..").text.lower()
                if 'public' in label:
                    radio.click()
                    log("✅ Set to Public")
                    return True
                    
        except Exception as e:
            log(f"⚠️ Visibility error: {e}")
        
        return False
    
    def _click_publish(self, driver) -> bool:
        """Click the Publish/Done button"""
        log("Looking for Publish button...")
        
        try:
            # Look for Publish or Done button
            buttons = driver.find_elements(By.TAG_NAME, "button")
            for btn in buttons:
                text = btn.text.lower()
                if ('publish' in text or 'done' in text) and btn.is_enabled():
                    btn.click()
                    log("✅ Clicked Publish")
                    return True
            
            # Alternative XPath
            publish_btn = driver.find_element(By.XPATH, 
                "//button[contains(text(), 'Publish') or contains(text(), 'Done')]")
            publish_btn.click()
            log("✅ Clicked Publish")
            return True
            
        except:
            log("❌ Publish button not found")
            return False
    
    def _wait_for_publish_success(self, driver, timeout=120) -> Optional[str]:
        """Wait for successful publish and return video URL"""
        log("Waiting for publish to complete...")
        start = time.time()
        
        while time.time() - start < timeout:
            try:
                page_text = driver.page_source.lower()
                
                # Success indicators
                if 'video published' in page_text or 'your video is live' in page_text:
                    log("✅ Video published!")
                    
                    # Try to extract video URL
                    try:
                        link = driver.find_element(By.XPATH, "//a[contains(@href, 'youtube.com/shorts')]")
                        return link.get_attribute('href')
                    except:
                        pass
                    
                    try:
                        link = driver.find_element(By.XPATH, "//a[contains(@href, 'youtu.be')]")
                        return link.get_attribute('href')
                    except:
                        pass
                    
                    return "https://youtube.com"
                
                # Check for processing message
                if 'processing' in page_text:
                    time.sleep(5)
                    continue
                    
            except:
                pass
            
            time.sleep(3)
        
        return None
    
    def _upload_sync(self, video_path: Path, title: str, description: str, hashtags: List[str]) -> YouTubeUploadResult:
        """Main upload flow"""
        
        if not video_path.exists():
            return YouTubeUploadResult(success=False, error=f"File not found: {video_path}")
        
        if not self.check_cookies_valid():
            return YouTubeUploadResult(success=False, error="No valid cookies")
        
        # Build description with hashtags
        hashtag_str = ' '.join([f"#{h.lstrip('#')}" for h in hashtags[:15]])
        full_description = f"{description}\n\n{hashtag_str} #Shorts"
        
        driver = None
        try:
            log("═"*60)
            log("📹 STARTING YOUTUBE UPLOAD")
            log(f"Video: {video_path.name}")
            log(f"Title: {title[:50]}...")
            log("═"*60)
            
            driver = self._create_driver()
            
            # Step 1: Load cookies
            log("Step 1: Loading cookies...")
            if not self._load_cookies(driver):
                driver.quit()
                return YouTubeUploadResult(success=False, error="Cookie load failed")
            
            # Step 2: Navigate to Studio upload
            log("Step 2: Going to YouTube Studio...")
            driver.get("https://studio.youtube.com")
            time.sleep(3)
            
            # Click Create/Upload button
            try:
                create_btn = driver.find_element(By.XPATH, "//button[contains(@id, 'create')]")
                create_btn.click()
                time.sleep(1)
                
                upload_btn = driver.find_element(By.XPATH, "//*[contains(text(), 'Upload video')]")
                upload_btn.click()
                time.sleep(2)
            except:
                # Direct upload URL
                driver.get("https://studio.youtube.com/channel/UC/videos/upload?d=ud")
                time.sleep(3)
            
            self._screenshot(driver, "upload_page")
            
            # Step 3: Wait for upload ready
            if not self._wait_for_upload_ready(driver):
                self._screenshot(driver, "upload_not_ready")
                driver.quit()
                return YouTubeUploadResult(success=False, error="Upload page not ready")
            
            # Step 4: Upload file
            log("Step 3: Uploading video...")
            if not self._upload_file(driver, video_path):
                self._screenshot(driver, "upload_fail")
                driver.quit()
                return YouTubeUploadResult(success=False, error="File upload failed")
            
            # Step 5: Wait for processing
            log("Step 4: Processing...")
            time.sleep(5)  # Initial wait
            
            # Step 6: Enter details
            log("Step 5: Entering details...")
            self._enter_details(driver, title, full_description)
            self._screenshot(driver, "details_entered")
            
            # Mark as Short if possible
            self._set_as_short(driver)
            
            # Step 7: Set visibility
            log("Step 6: Setting visibility...")
            self._set_visibility_public(driver)
            self._screenshot(driver, "visibility_set")
            
            # Step 8: Publish
            log("Step 7: Publishing...")
            if not self._click_publish(driver):
                self._screenshot(driver, "publish_fail")
                driver.quit()
                return YouTubeUploadResult(success=False, error="Publish failed")
            
            # Wait for success
            video_url = self._wait_for_publish_success(driver)
            self._screenshot(driver, "final")
            
            driver.quit()
            
            if video_url:
                log(f"🎉 SUCCESS! {video_url}")
                return YouTubeUploadResult(success=True, video_url=video_url)
            else:
                log("⚠️ Upload uncertain - check YouTube Studio")
                return YouTubeUploadResult(success=False, error="Verify in YouTube Studio")
            
        except Exception as e:
            log(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            
            if driver:
                self._screenshot(driver, "error")
                try:
                    driver.quit()
                except:
                    pass
            
            return YouTubeUploadResult(success=False, error=str(e)[:200])
    
    async def upload(self, video_path: Path, title: str, description: str = "", 
                     hashtags: List[str] = None) -> YouTubeUploadResult:
        """Async upload wrapper"""
        import asyncio
        
        if not SELENIUM_AVAILABLE:
            return YouTubeUploadResult(success=False, error="Selenium not installed")
        
        hashtags = hashtags or ['fyp', 'viral', 'shorts']
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self._executor,
            self._upload_sync,
            video_path, title, description, hashtags
        )


class HybridYouTubeManager:
    """Wrapper to match TikTok interface"""
    
    def __init__(self, cookies_file: Path = None, headless: bool = True):
        self.uploader = YouTubeShortsUploader(cookies_file, headless)
        self.use_library = False  # Always Selenium
    
    def check_cookies_valid(self) -> bool:
        return self.uploader.check_cookies_valid()
    
    def interactive_login(self) -> bool:
        return self.uploader.interactive_login()
    
    async def upload(self, video_path: Path, title: str, description: str = "",
                     hashtags: List[str] = None, **kwargs) -> YouTubeUploadResult:
        return await self.uploader.upload(video_path, title, description, hashtags)


if __name__ == "__main__":
    import asyncio
    
    print("🎬 YouTube Shorts Uploader Test")
    
    uploader = YouTubeShortsUploader()
    
    if not uploader.check_cookies_valid():
        print("\n❌ No valid cookies. Run interactive login first.")
        choice = input("Login now? (y/n): ")
        if choice.lower() == 'y':
            uploader.interactive_login()
    else:
        print("✅ Cookies valid")
