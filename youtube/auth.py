"""
YouTube OAuth2 Authentication Handler

Handles the OAuth2 flow for YouTube Data API v3 access.
Supports both interactive browser-based auth and headless/server auth.
"""

import os
import json
import webbrowser
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse
import threading

try:
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import Flow, InstalledAppFlow
    GOOGLE_AUTH_AVAILABLE = True
except ImportError:
    GOOGLE_AUTH_AVAILABLE = False
    print("⚠️  Google auth libraries not installed. Run: pip install google-auth google-auth-oauthlib")


class YouTubeAuthError(Exception):
    """Custom exception for YouTube auth errors"""
    pass


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """HTTP handler for OAuth callback"""
    
    def log_message(self, format, *args):
        # Suppress HTTP server logs
        pass
    
    def do_GET(self):
        """Handle OAuth callback"""
        query = parse_qs(urlparse(self.path).query)
        
        if 'code' in query:
            self.server.auth_code = query['code'][0]
            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()
            html = '''
                <!DOCTYPE html>
                <html>
                <head>
                    <meta charset="UTF-8">
                    <title>YouTube Auth Success</title>
                    <style>
                        body {
                            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                            display: flex;
                            justify-content: center;
                            align-items: center;
                            height: 100vh;
                            margin: 0;
                            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                        }
                        .card {
                            background: white;
                            padding: 40px 60px;
                            border-radius: 20px;
                            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
                            text-align: center;
                        }
                        h1 { color: #2d3748; margin-bottom: 10px; }
                        p { color: #718096; font-size: 18px; }
                        .icon { font-size: 60px; margin-bottom: 20px; color: #48bb78; }
                    </style>
                </head>
                <body>
                    <div class="card">
                        <div class="icon">&#10004;</div>
                        <h1>Authorization Successful!</h1>
                        <p>You can close this window and return to the application.</p>
                    </div>
                </body>
                </html>
            '''
            self.wfile.write(html.encode('utf-8'))
        else:
            error = query.get('error', ['Unknown error'])[0]
            self.server.auth_code = None
            self.server.auth_error = error
            self.send_response(400)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(f'''
                <!DOCTYPE html>
                <html>
                <head><title>Auth Error</title></head>
                <body>
                    <h1>Authorization Failed</h1>
                    <p>Error: {error}</p>
                </body>
                </html>
            '''.encode())


class YouTubeAuth:
    """
    Handles YouTube OAuth2 authentication flow
    
    Supports:
    - Browser-based OAuth flow
    - Token persistence and refresh
    - Multiple account management
    """
    
    SCOPES = [
        'https://www.googleapis.com/auth/youtube.upload',
        'https://www.googleapis.com/auth/youtube',
        'https://www.googleapis.com/auth/youtube.readonly'
    ]
    
    def __init__(
        self,
        client_id: str = None,
        client_secret: str = None,
        credentials_path: Path = None,
        token_path: Path = None
    ):
        """
        Initialize YouTube Auth
        
        Args:
            client_id: OAuth client ID
            client_secret: OAuth client secret
            credentials_path: Path to client_secrets.json (alternative to client_id/secret)
            token_path: Path to store/load token
        """
        if not GOOGLE_AUTH_AVAILABLE:
            raise YouTubeAuthError("Google auth libraries not installed")
        
        self.client_id = client_id or os.getenv('YOUTUBE_CLIENT_ID')
        self.client_secret = client_secret or os.getenv('YOUTUBE_CLIENT_SECRET')
        self.redirect_uri = os.getenv('YOUTUBE_REDIRECT_URI', 'http://localhost:8080/oauth2callback')
        
        # Set default paths
        base_dir = Path(__file__).parent.parent
        self.credentials_path = credentials_path or base_dir / 'config' / 'youtube_client_secrets.json'
        self.token_path = token_path or base_dir / 'config' / 'youtube_token.json'
        
        self._credentials: Optional[Credentials] = None
    
    def _get_client_config(self) -> Dict[str, Any]:
        """Get OAuth client configuration"""
        # Try loading from credentials file first
        if self.credentials_path and self.credentials_path.exists():
            with open(self.credentials_path, 'r') as f:
                return json.load(f)
        
        # Build from environment variables
        if not self.client_id or not self.client_secret:
            raise YouTubeAuthError(
                "YouTube credentials not configured. Set YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET "
                "in .env or provide a client_secrets.json file."
            )
        
        return {
            "installed": {
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [self.redirect_uri, "urn:ietf:wg:oauth:2.0:oob"]
            }
        }
    
    def _save_credentials(self, credentials: Credentials):
        """Save credentials to token file"""
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        
        token_data = {
            'token': credentials.token,
            'refresh_token': credentials.refresh_token,
            'token_uri': credentials.token_uri,
            'client_id': credentials.client_id,
            'client_secret': credentials.client_secret,
            'scopes': list(credentials.scopes) if credentials.scopes else self.SCOPES,
            'expiry': credentials.expiry.isoformat() if credentials.expiry else None
        }
        
        with open(self.token_path, 'w') as f:
            json.dump(token_data, f, indent=2)
        
        print(f"✅ Token saved to: {self.token_path}")
    
    def _load_credentials(self) -> Optional[Credentials]:
        """Load credentials from token file"""
        if not self.token_path.exists():
            return None
        
        try:
            with open(self.token_path, 'r') as f:
                token_data = json.load(f)
            
            credentials = Credentials(
                token=token_data.get('token'),
                refresh_token=token_data.get('refresh_token'),
                token_uri=token_data.get('token_uri', 'https://oauth2.googleapis.com/token'),
                client_id=token_data.get('client_id') or self.client_id,
                client_secret=token_data.get('client_secret') or self.client_secret,
                scopes=token_data.get('scopes', self.SCOPES)
            )
            
            # Set expiry if present
            if token_data.get('expiry'):
                credentials._expiry = datetime.fromisoformat(token_data['expiry'].replace('Z', '+00:00'))
            
            return credentials
            
        except Exception as e:
            print(f"⚠️  Failed to load token: {e}")
            return None
    
    def get_credentials(self, force_refresh: bool = False) -> Credentials:
        """
        Get valid credentials, refreshing or re-authenticating as needed
        
        Args:
            force_refresh: Force token refresh even if valid
            
        Returns:
            Valid Credentials object
        """
        # Try loading cached credentials
        if not self._credentials:
            self._credentials = self._load_credentials()
        
        # Check if credentials need refresh
        if self._credentials:
            if force_refresh or (self._credentials.expired and self._credentials.refresh_token):
                try:
                    self._credentials.refresh(Request())
                    self._save_credentials(self._credentials)
                    print("✅ Token refreshed successfully")
                    return self._credentials
                except Exception as e:
                    print(f"⚠️  Token refresh failed: {e}")
                    self._credentials = None
            elif self._credentials.valid:
                return self._credentials
        
        # Need to authenticate
        return self.authenticate()
    
    def authenticate(self, headless: bool = False) -> Credentials:
        """
        Run OAuth authentication flow
        
        Args:
            headless: If True, print URL for manual auth instead of opening browser
            
        Returns:
            Authenticated Credentials object
        """
        client_config = self._get_client_config()
        
        # Create flow
        flow = Flow.from_client_config(
            client_config,
            scopes=self.SCOPES,
            redirect_uri=self.redirect_uri
        )
        
        if headless:
            return self._authenticate_headless(flow)
        else:
            return self._authenticate_browser(flow)
    
    def _authenticate_browser(self, flow: Flow) -> Credentials:
        """Interactive browser-based authentication"""
        # Parse port from redirect URI
        parsed = urlparse(self.redirect_uri)
        port = parsed.port or 8080
        
        # Get authorization URL
        auth_url, state = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent'
        )
        
        print(f"\n🔐 Opening browser for YouTube authorization...")
        print(f"   If browser doesn't open, visit: {auth_url}\n")
        
        # Start local server
        server = HTTPServer(('localhost', port), OAuthCallbackHandler)
        server.auth_code = None
        server.auth_error = None
        
        # Open browser
        webbrowser.open(auth_url)
        
        # Wait for callback
        server.handle_request()
        
        if server.auth_error:
            raise YouTubeAuthError(f"Authorization failed: {server.auth_error}")
        
        if not server.auth_code:
            raise YouTubeAuthError("No authorization code received")
        
        # Exchange code for token
        flow.fetch_token(code=server.auth_code)
        
        self._credentials = flow.credentials
        self._save_credentials(self._credentials)
        
        print("✅ YouTube authentication successful!")
        return self._credentials
    
    def _authenticate_headless(self, flow: Flow) -> Credentials:
        """Headless/server-based authentication (manual URL copy)"""
        auth_url, state = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent'
        )
        
        print("\n" + "="*60)
        print("🔐 YOUTUBE AUTHORIZATION REQUIRED")
        print("="*60)
        print(f"\n1. Open this URL in a browser:\n\n{auth_url}\n")
        print("2. Authorize the application")
        print("3. Copy the authorization code from the redirect URL")
        print("   (The code appears after 'code=' in the URL)")
        print("\n" + "="*60)
        
        auth_code = input("\n📝 Enter authorization code: ").strip()
        
        if not auth_code:
            raise YouTubeAuthError("No authorization code provided")
        
        # Exchange code for token
        flow.fetch_token(code=auth_code)
        
        self._credentials = flow.credentials
        self._save_credentials(self._credentials)
        
        print("✅ YouTube authentication successful!")
        return self._credentials
    
    def revoke(self):
        """Revoke current credentials"""
        if self._credentials and self._credentials.token:
            import requests
            requests.post(
                'https://oauth2.googleapis.com/revoke',
                params={'token': self._credentials.token},
                headers={'content-type': 'application/x-www-form-urlencoded'}
            )
        
        self._credentials = None
        if self.token_path.exists():
            self.token_path.unlink()
        
        print("✅ Credentials revoked")
    
    def is_authenticated(self) -> bool:
        """Check if we have valid credentials"""
        try:
            creds = self._load_credentials()
            if creds and creds.valid:
                return True
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
                return creds.valid
            return False
        except Exception:
            return False
    
    def get_account_info(self) -> Optional[Dict]:
        """Get info about the authenticated YouTube account"""
        if not self.is_authenticated():
            return None
        
        try:
            from googleapiclient.discovery import build
            
            youtube = build('youtube', 'v3', credentials=self.get_credentials())
            response = youtube.channels().list(
                part='snippet,statistics',
                mine=True
            ).execute()
            
            if response.get('items'):
                channel = response['items'][0]
                return {
                    'id': channel['id'],
                    'title': channel['snippet']['title'],
                    'description': channel['snippet'].get('description', ''),
                    'thumbnail': channel['snippet']['thumbnails']['default']['url'],
                    'subscriber_count': channel['statistics'].get('subscriberCount', 'Hidden'),
                    'video_count': channel['statistics'].get('videoCount', 0),
                    'view_count': channel['statistics'].get('viewCount', 0)
                }
            return None
            
        except Exception as e:
            print(f"⚠️  Failed to get account info: {e}")
            return None


def setup_youtube_auth():
    """Interactive setup for YouTube authentication"""
    print("\n" + "="*60)
    print("📺 YOUTUBE API SETUP")
    print("="*60)
    print("""
Before proceeding, you need to:

1. Go to Google Cloud Console: https://console.cloud.google.com/
2. Create a new project (or select existing)
3. Enable "YouTube Data API v3"
4. Go to "Credentials" → "Create Credentials" → "OAuth client ID"
5. Choose "Desktop app" as application type
6. Download the credentials JSON or copy Client ID/Secret

You'll need:
- Client ID
- Client Secret
""")
    
    client_id = input("📝 Enter Client ID: ").strip()
    client_secret = input("📝 Enter Client Secret: ").strip()
    
    if not client_id or not client_secret:
        print("❌ Client ID and Secret are required")
        return False
    
    try:
        auth = YouTubeAuth(client_id=client_id, client_secret=client_secret)
        credentials = auth.authenticate()
        
        # Test by getting account info
        info = auth.get_account_info()
        if info:
            print(f"\n✅ Connected to: {info['title']}")
            print(f"   Subscribers: {info['subscriber_count']}")
            print(f"   Videos: {info['video_count']}")
        
        return True
        
    except Exception as e:
        print(f"❌ Authentication failed: {e}")
        return False


if __name__ == "__main__":
    setup_youtube_auth()
