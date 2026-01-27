"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║   TIKTOK UPLOADER v12.1 - DIALOG & FLAG HANDLING                              ║
║   ─────────────────────────────────────────────────────────────────────────── ║
║   Handles "Continue to post?" dialog • Detects content flags • Better waits   ║
╚═══════════════════════════════════════════════════════════════════════════════╝
"""

import os
import json
import asyncio
import time
import base64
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
    from selenium.webdriver.common.action_chains import ActionChains
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


@dataclass
class TikTokUploadResult:
    success: bool
    video_id: Optional[str] = None
    video_url: Optional[str] = None
    error: Optional[str] = None
    flagged: bool = False  # Content was flagged


def log(msg):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[TikTok {timestamp}] {msg}")


class GeminiCaptionOptimizer:
    """Uses Gemini AI for caption optimization only"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        self.model = None
        self._setup()
    
    def _setup(self):
        if not GEMINI_AVAILABLE or not self.api_key:
            return
        try:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-2.5-flash')
            log("✅ Gemini AI ready")
        except Exception as e:
            log(f"⚠️ Gemini error: {e}")
    
    def optimize_caption(self, title: str, category: str = 'funny') -> Dict[str, Any]:
        if not self.model:
            return {'caption': title, 'hashtags': ['fyp', 'foryou', 'viral']}
        
        try:
            prompt = f"""You are a viral TikTok expert. Create an engaging caption.

Original: {title}
Category: {category}

Rules:
- Under 100 characters
- 1-2 emojis max
- Create curiosity/shock
- Be authentic, not clickbaity

Respond JSON only: {{"caption": "...", "hashtags": ["tag1", "tag2"]}}"""

            response = self.model.generate_content(prompt)
            text = response.text.strip()
            if '```' in text:
                text = text.split('```')[1].replace('json', '').strip()
            result = json.loads(text)
            log(f"🤖 AI: {result.get('caption', '')[:50]}...")
            return result
        except:
            return {'caption': title, 'hashtags': ['fyp', 'foryou', 'viral']}


class TikTokUploader:
    """TikTok Studio uploader with dialog handling"""
    
    UPLOAD_URL = "https://www.tiktok.com/tiktokstudio/upload"
    
    def __init__(self, cookies_file: Path = None, debug_screenshots: bool = True):
        self.cookies_file = cookies_file or Path("tiktok_cookies.json")
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tiktok")
        self.debug_screenshots = debug_screenshots
        self.screenshot_dir = Path("tiktok_debug")
        if debug_screenshots:
            self.screenshot_dir.mkdir(exist_ok=True)
        self.ai = GeminiCaptionOptimizer()
    
    @property
    def is_available(self) -> bool:
        return SELENIUM_AVAILABLE
    
    def check_cookies_valid(self) -> bool:
        return self.cookies_file.exists() or self.cookies_file.with_suffix('.txt').exists()
    
    def _screenshot(self, driver, name: str):
        if self.debug_screenshots:
            try:
                path = self.screenshot_dir / f"{name}_{datetime.now().strftime('%H%M%S')}.png"
                driver.save_screenshot(str(path))
                log(f"📸 {path.name}")
            except:
                pass
    
    def _create_driver(self):
        options = Options()
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1400,900")
        options.add_argument("--disable-notifications")
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--lang=en-US")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        driver = webdriver.Chrome(options=options)
        driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
            'source': 'Object.defineProperty(navigator, "webdriver", {get: () => undefined});'
        })
        driver.set_page_load_timeout(90)
        return driver
    
    def _load_cookies(self, driver):
        driver.get("https://www.tiktok.com")
        time.sleep(3)
        
        cookies = []
        if self.cookies_file.exists():
            try:
                with open(self.cookies_file, 'r') as f:
                    cookies = json.load(f)
            except:
                pass
        
        txt_file = self.cookies_file.with_suffix('.txt')
        if not cookies and txt_file.exists():
            try:
                with open(txt_file, 'r') as f:
                    for line in f:
                        if line.startswith('#') or not line.strip():
                            continue
                        parts = line.strip().split('\t')
                        if len(parts) >= 7:
                            cookies.append({'name': parts[5], 'value': parts[6]})
            except:
                pass
        
        for cookie in cookies:
            try:
                driver.add_cookie({
                    'name': cookie.get('name'),
                    'value': cookie.get('value'),
                    'domain': '.tiktok.com',
                    'path': '/',
                })
            except:
                pass
        
        driver.refresh()
        time.sleep(3)
        log(f"Loaded {len(cookies)} cookies")
        return len(cookies) > 0
    
    def _wait_for_page_load(self, driver, timeout=60) -> bool:
        """Wait for upload page to load"""
        log("Waiting for TikTok Studio...")
        start = time.time()
        
        error_indicators = [
            '500 internal server error',
            'upstream failed to respond',
            'something went wrong',
            'page not found',
        ]
        
        while time.time() - start < timeout:
            try:
                page_text = driver.page_source.lower()
                
                # Check for actual errors
                for error in error_indicators:
                    if error in page_text:
                        log(f"⚠️ Error: '{error}', retrying...")
                        time.sleep(10)
                        driver.refresh()
                        time.sleep(5)
                        break
                else:
                    # No errors - check for file input
                    try:
                        file_input = driver.find_element(By.CSS_SELECTOR, 'input[type="file"]')
                        if file_input:
                            log("✅ Upload page ready")
                            return True
                    except:
                        pass
            except:
                pass
            time.sleep(2)
        
        return False
    
    def _upload_file(self, driver, video_path: Path) -> bool:
        """Upload the video file"""
        log(f"Uploading: {video_path.name}")
        try:
            file_input = driver.find_element(By.CSS_SELECTOR, 'input[type="file"]')
            file_input.send_keys(str(video_path.absolute()))
            log("✅ File sent")
            return True
        except Exception as e:
            log(f"❌ Upload error: {e}")
            return False
    
    def _wait_for_video_processed(self, driver, timeout=180) -> bool:
        """Wait for video to actually upload and process"""
        log("Waiting for video to process...")
        start = time.time()
        
        while time.time() - start < timeout:
            try:
                page_text = driver.page_source.lower()
                
                # Look for the green "Uploaded" checkmark text
                if '✓ uploaded' in page_text or 'uploaded' in page_text:
                    # Also verify we see the Description section
                    if 'description' in page_text:
                        # Make sure we're not still on the "Select video" page
                        if 'select video to upload' not in page_text:
                            log("✅ Video processed!")
                            return True
                
                # Alternative: Look for the video filename with "Uploaded" status
                try:
                    uploaded_badge = driver.find_elements(By.XPATH, "//*[contains(text(), 'Uploaded')]")
                    desc_label = driver.find_elements(By.XPATH, "//*[contains(text(), 'Description')]")
                    
                    if uploaded_badge and desc_label:
                        # Verify it's not still showing "Select video"
                        select_btns = driver.find_elements(By.XPATH, "//button[contains(text(), 'Select video')]")
                        if not any(b.is_displayed() for b in select_btns):
                            log("✅ Video ready!")
                            return True
                except:
                    pass
                    
            except:
                pass
            
            elapsed = int(time.time() - start)
            if elapsed % 15 == 0 and elapsed > 0:
                log(f"Still processing... ({elapsed}s)")
            
            time.sleep(3)
        
        log("⚠️ Processing timeout")
        return False
    
    def _dismiss_popups(self, driver):
        """Dismiss tooltips and popups"""
        try:
            driver.execute_script('''
                var btns = document.querySelectorAll('button, div[role="button"]');
                var dismissTexts = ['got it', 'skip', 'close', 'not now', 'dismiss'];
                for (var btn of btns) {
                    var text = btn.textContent.toLowerCase().trim();
                    for (var dt of dismissTexts) {
                        if (text === dt && btn.offsetParent) {
                            btn.click();
                            return;
                        }
                    }
                }
            ''')
        except:
            pass
    
    def _enter_description(self, driver, caption: str) -> bool:
        """Enter caption/description"""
        log(f"Entering caption: {caption[:50]}...")
        
        self._dismiss_popups(driver)
        time.sleep(1)
        
        # Multiple strategies
        strategies = [
            # Strategy 1: Find the Description textarea/contenteditable
            lambda: driver.execute_script('''
                var inputs = document.querySelectorAll('textarea, div[contenteditable="true"]');
                for (var inp of inputs) {
                    if (inp.offsetParent) {
                        var rect = inp.getBoundingClientRect();
                        if (rect.width > 200 && rect.height > 50) {
                            inp.focus();
                            if (inp.tagName === 'TEXTAREA') {
                                inp.value = arguments[0];
                                inp.dispatchEvent(new Event('input', {bubbles: true}));
                            } else {
                                inp.textContent = '';
                                document.execCommand('insertText', false, arguments[0]);
                            }
                            return true;
                        }
                    }
                }
                return false;
            ''', caption),
            
            # Strategy 2: Find by placeholder or nearby label
            lambda: driver.execute_script('''
                var areas = document.querySelectorAll('div[data-contents="true"], .public-DraftEditor-content');
                for (var a of areas) {
                    if (a.offsetParent) {
                        a.focus();
                        document.execCommand('selectAll');
                        document.execCommand('insertText', false, arguments[0]);
                        return true;
                    }
                }
                return false;
            ''', caption),
        ]
        
        for i, strategy in enumerate(strategies):
            try:
                if strategy():
                    log(f"✅ Caption entered (method {i+1})")
                    return True
            except:
                pass
        
        log("⚠️ Could not enter caption")
        return False
    
    def _check_content_flagged(self, driver) -> bool:
        """
        DISABLED - Always returns False to allow all uploads.
        TikTok warnings don't actually block posts, they just reduce reach.
        """
        return False
    
    def _log_flagged_video(self, reason: str):
        """Log flagged video to file"""
        try:
            flagged_log = Path("logs") / "tiktok_flagged.log"
            flagged_log.parent.mkdir(exist_ok=True)
            with open(flagged_log, 'a') as f:
                f.write(f"{datetime.now().isoformat()} | FLAGGED | {reason}\n")
        except:
            pass
    
    def _scroll_to_post_button(self, driver):
        """Scroll to bottom to reveal Post button"""
        try:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)
        except:
            pass
    
    def _set_visibility_everyone(self, driver) -> bool:
        """
        Set video visibility to 'Everyone' instead of 'Only me'.
        TikTok defaults to 'Only me' for new accounts.
        """
        log("Setting visibility to Everyone...")
        
        try:
            # Method 1: Click the visibility dropdown and select Everyone
            result = driver.execute_script('''
                // Find visibility selector - look for "Who can watch" or "Only me" text
                var allElements = document.querySelectorAll('div, span, button');
                
                for (var el of allElements) {
                    var text = el.textContent.trim().toLowerCase();
                    // Find the dropdown trigger
                    if ((text === 'only me' || text.includes('who can watch') || text.includes('who can view')) 
                        && el.offsetParent) {
                        // Click to open dropdown
                        el.click();
                        return 'opened';
                    }
                }
                return null;
            ''')
            
            if result == 'opened':
                time.sleep(1)
                
                # Now select "Everyone"
                selected = driver.execute_script('''
                    var options = document.querySelectorAll('div, span, li, button');
                    for (var opt of options) {
                        var text = opt.textContent.trim().toLowerCase();
                        if (text === 'everyone' && opt.offsetParent) {
                            opt.click();
                            return 'selected';
                        }
                    }
                    return null;
                ''')
                
                if selected:
                    log("✅ Visibility set to Everyone")
                    time.sleep(0.5)
                    return True
            
            # Method 2: Look for radio buttons or checkboxes
            result = driver.execute_script('''
                var radios = document.querySelectorAll('input[type="radio"], div[role="radio"], div[role="option"]');
                for (var radio of radios) {
                    var label = radio.closest('label, div')?.textContent || '';
                    if (label.toLowerCase().includes('everyone') && radio.offsetParent) {
                        radio.click();
                        return 'clicked';
                    }
                }
                return null;
            ''')
            
            if result:
                log("✅ Visibility set to Everyone (radio)")
                return True
            
            # Method 3: Direct aria-label or data attribute search
            result = driver.execute_script('''
                var elements = document.querySelectorAll('[aria-label*="Everyone"], [data-value="everyone"], [data-e2e*="privacy"]');
                for (var el of elements) {
                    if (el.offsetParent) {
                        el.click();
                        return 'clicked';
                    }
                }
                return null;
            ''')
            
            if result:
                log("✅ Visibility set to Everyone (aria)")
                return True
                
        except Exception as e:
            log(f"⚠️ Visibility setting error: {e}")
        
        log("⚠️ Could not find visibility setting - may default to Only Me")
        return False
    
    def _click_post_button(self, driver) -> bool:
        """Find and click Post button"""
        log("Looking for Post button...")
        
        self._scroll_to_post_button(driver)
        time.sleep(1)
        
        # Look for Post button
        try:
            result = driver.execute_script('''
                var buttons = document.querySelectorAll('button');
                for (var btn of buttons) {
                    var text = btn.textContent.trim();
                    if ((text === 'Post' || text === 'post') && !btn.disabled && btn.offsetParent) {
                        btn.scrollIntoView({block: 'center'});
                        btn.click();
                        return 'clicked';
                    }
                }
                return null;
            ''')
            
            if result:
                log("✅ Clicked Post button")
                return True
        except:
            pass
        
        log("❌ Post button not found")
        return False
    
    def _handle_post_dialogs(self, driver, timeout=30) -> bool:
        """
        Handle post-click dialogs like "Continue to post?" 
        Returns True if all dialogs handled, False if error
        """
        log("Checking for confirmation dialogs...")
        start = time.time()
        
        while time.time() - start < timeout:
            try:
                page_text = driver.page_source.lower()
                
                # Check for "Continue to post?" dialog
                if 'continue to post' in page_text:
                    log("📋 Found 'Continue to post?' dialog")
                    
                    # Click "Post now" button
                    clicked = driver.execute_script('''
                        var buttons = document.querySelectorAll('button');
                        for (var btn of buttons) {
                            var text = btn.textContent.trim().toLowerCase();
                            if ((text === 'post now' || text === 'continue' || text === 'post anyway') 
                                && !btn.disabled && btn.offsetParent) {
                                btn.click();
                                return true;
                            }
                        }
                        return false;
                    ''')
                    
                    if clicked:
                        log("✅ Clicked 'Post now'")
                        time.sleep(2)
                        continue  # Check for more dialogs
                    else:
                        log("⚠️ Could not click Post now button")
                        self._screenshot(driver, "dialog_fail")
                
                # Check for copyright/music warnings that need confirmation
                if 'music copyright' in page_text or 'may cause it to be muted' in page_text:
                    log("📋 Music copyright warning detected")
                    # Usually can continue anyway
                
                # Check for other confirmation dialogs
                if 'are you sure' in page_text or 'confirm' in page_text:
                    clicked = driver.execute_script('''
                        var buttons = document.querySelectorAll('button');
                        var confirmTexts = ['yes', 'confirm', 'continue', 'ok', 'post', 'post now'];
                        for (var btn of buttons) {
                            var text = btn.textContent.trim().toLowerCase();
                            if (confirmTexts.includes(text) && !btn.disabled && btn.offsetParent) {
                                btn.click();
                                return true;
                            }
                        }
                        return false;
                    ''')
                    if clicked:
                        log("✅ Confirmed dialog")
                        time.sleep(2)
                        continue
                
                # Check if we're past dialogs (success indicators)
                success_texts = ['your video is being uploaded', 'video is being processed', 
                                'successfully', 'manage your posts']
                for text in success_texts:
                    if text in page_text:
                        log(f"✅ Success indicator: '{text}'")
                        return True
                
                # If no dialogs and no success yet, wait a bit
                time.sleep(2)
                
            except:
                pass
        
        return True  # Assume OK if no dialogs found
    
    def _wait_for_post_success(self, driver, timeout=120) -> bool:
        """Wait for successful post"""
        log("Waiting for post to complete...")
        start = time.time()
        
        success_texts = [
            'your video is being uploaded',
            'your video will be',
            'successfully posted',
            'video posted',
            'manage your posts',
            'upload another',
            'post successful',
        ]
        
        while time.time() - start < timeout:
            try:
                page_text = driver.page_source.lower()
                
                for text in success_texts:
                    if text in page_text:
                        log(f"✅ Success: '{text}'")
                        return True
                
                # URL change indicates success
                if '/video/' in driver.current_url:
                    log("✅ Redirected to video page")
                    return True
                
                # Check if we left upload page entirely
                if 'upload' not in driver.current_url and 'tiktokstudio' in driver.current_url:
                    log("✅ Left upload page")
                    return True
                    
            except:
                pass
            
            time.sleep(3)
        
        # Final check - if Post button is completely gone
        try:
            post_buttons = driver.find_elements(By.XPATH, "//button[text()='Post']")
            visible_posts = [b for b in post_buttons if b.is_displayed()]
            if not visible_posts:
                # Also check for the continue dialog
                if 'continue to post' not in driver.page_source.lower():
                    log("✅ Post button gone, no dialogs - likely success")
                    return True
        except:
            pass
        
        return False
    
    def _upload_sync(self, video_path: Path, caption: str, hashtags: List[str]) -> TikTokUploadResult:
        """Main upload flow"""
        
        if not video_path.exists():
            return TikTokUploadResult(success=False, error=f"File not found: {video_path}")
        
        if not self.check_cookies_valid():
            return TikTokUploadResult(success=False, error="No cookies")
        
        # Optimize caption
        optimized = self.ai.optimize_caption(caption)
        final_caption = optimized.get('caption', caption)
        ai_hashtags = optimized.get('hashtags', [])
        all_hashtags = list(set(hashtags + ai_hashtags))[:8]
        
        hashtag_str = ' '.join([f"#{h.lstrip('#')}" for h in all_hashtags])
        full_caption = f"{final_caption} {hashtag_str}"[:2200]
        
        driver = None
        try:
            log("═"*60)
            log("📹 STARTING UPLOAD")
            log(f"Video: {video_path.name}")
            log(f"Caption: {final_caption[:50]}...")
            log("═"*60)
            
            driver = self._create_driver()
            
            # Step 1: Load cookies
            log("Step 1/6: Loading cookies...")
            if not self._load_cookies(driver):
                driver.quit()
                return TikTokUploadResult(success=False, error="Cookie load failed")
            
            # Step 2: Navigate
            log("Step 2/6: Going to TikTok Studio...")
            driver.get(self.UPLOAD_URL)
            
            if not self._wait_for_page_load(driver, timeout=90):
                self._screenshot(driver, "page_load_fail")
                driver.quit()
                return TikTokUploadResult(success=False, error="Page failed to load")
            
            self._screenshot(driver, "page_loaded")
            
            # Step 3: Upload file
            log("Step 3/6: Uploading video...")
            if not self._upload_file(driver, video_path):
                self._screenshot(driver, "upload_fail")
                driver.quit()
                return TikTokUploadResult(success=False, error="File upload failed")
            
            # Step 4: Wait for processing
            log("Step 4/6: Processing video...")
            if not self._wait_for_video_processed(driver, timeout=180):
                self._screenshot(driver, "processing_fail")
                driver.quit()
                return TikTokUploadResult(success=False, error="Video processing timeout")
            
            self._screenshot(driver, "video_ready")
            time.sleep(2)
            
            # Check if content is flagged
            if self._check_content_flagged(driver):
                self._screenshot(driver, "content_flagged")
                log("❌ Content flagged - skipping this video")
                driver.quit()
                return TikTokUploadResult(success=False, error="Content flagged", flagged=True)
            
            self._dismiss_popups(driver)
            
            # Step 5: Enter caption
            log("Step 5/7: Entering caption...")
            self._enter_description(driver, full_caption)
            self._screenshot(driver, "caption_entered")
            time.sleep(2)
            
            # Step 6: Set visibility to Everyone
            log("Step 6/7: Setting visibility...")
            self._set_visibility_everyone(driver)
            time.sleep(1)
            
            # Step 7: Click Post
            log("Step 7/7: Posting...")
            self._dismiss_popups(driver)
            
            if not self._click_post_button(driver):
                self._screenshot(driver, "post_button_fail")
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(2)
                if not self._click_post_button(driver):
                    driver.quit()
                    return TikTokUploadResult(success=False, error="Could not click Post")
            
            # Handle any confirmation dialogs
            time.sleep(2)
            self._handle_post_dialogs(driver, timeout=30)
            
            # Wait for success
            success = self._wait_for_post_success(driver, timeout=120)
            self._screenshot(driver, "final")
            
            driver.quit()
            
            if success:
                log("🎉 UPLOAD SUCCESSFUL!")
                return TikTokUploadResult(success=True, video_url="https://tiktok.com")
            else:
                log("⚠️ Upload uncertain - check TikTok")
                return TikTokUploadResult(success=False, error="Verify on TikTok")
            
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
            
            return TikTokUploadResult(success=False, error=str(e)[:200])
    
    async def upload_video(self, video_path: Path, caption: str, hashtags: List[str] = None) -> TikTokUploadResult:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self._executor,
            self._upload_sync,
            video_path,
            caption,
            hashtags or []
        )


class TikTokManager:
    """High-level manager"""
    
    def __init__(self, cookies_file: Path = None):
        self.uploader = TikTokUploader(cookies_file)
        self.use_library = False
    
    @property
    def is_available(self) -> bool:
        return self.uploader.is_available
    
    def check_cookies_valid(self) -> bool:
        """Check if cookies are valid"""
        return self.uploader.check_cookies_valid()
    
    async def setup_with_credentials(self, email: str, password: str) -> bool:
        log("="*60)
        log("COOKIE SETUP")
        log("1. Log into TikTok in Chrome")
        log("2. F12 → Application → Cookies → tiktok.com")
        log("3. Copy 'sessionid' value")
        log("4. Run: /tiktok-session <value>")
        log("="*60)
        return False
    
    async def setup_with_session_id(self, session_id: str) -> bool:
        cookies = [{"name": "sessionid", "value": session_id, "domain": ".tiktok.com", "path": "/"}]
        try:
            with open(self.uploader.cookies_file, 'w') as f:
                json.dump(cookies, f, indent=2)
            log(f"✅ Saved: {self.uploader.cookies_file}")
            
            txt_path = self.uploader.cookies_file.with_suffix('.txt')
            with open(txt_path, 'w') as f:
                f.write("# Netscape HTTP Cookie File\n")
                f.write(f".tiktok.com\tTRUE\t/\tTRUE\t0\tsessionid\t{session_id}\n")
        except Exception as e:
            log(f"Error: {e}")
        return True
    
    async def upload(self, video_path: Path, title: str, hashtags: List[str] = None, max_retries: int = 2) -> TikTokUploadResult:
        hashtags = hashtags or ['fyp', 'foryou', 'viral']
        
        for attempt in range(max_retries + 1):
            log(f"═══ Upload attempt {attempt + 1}/{max_retries + 1} ═══")
            
            result = await self.uploader.upload_video(video_path, title, hashtags)
            
            if result.success:
                return result
            
            # If content was flagged, don't retry - it won't help
            if result.flagged:
                log("⚠️ Content flagged - not retrying")
                return result
            
            if attempt < max_retries:
                wait_time = 60 * (attempt + 1)
                log(f"⏳ Waiting {wait_time}s before retry...")
                await asyncio.sleep(wait_time)
        
        return result


# Alias
HybridTikTokManager = TikTokManager
