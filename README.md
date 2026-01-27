<p align="center">
  <h1 align="center">🧠 AURA</h1>
  <h3 align="center">Autonomous Universal Realtime Agent</h3>
  <p align="center">AI-Powered Content Factory for TikTok & YouTube Shorts</p>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-blue.svg"/>
  <img src="https://img.shields.io/badge/AI-Gemini%202.5%20Flash-orange.svg"/>
  <img src="https://img.shields.io/badge/Platform-TikTok%20%7C%20YouTube-red.svg"/>
  <img src="https://img.shields.io/badge/License-MIT-green.svg"/>
</p>

---

## 🌟 What is AURA?

AURA is a fully autonomous AI system that discovers viral content, creates optimized short-form videos, and uploads them to TikTok and YouTube Shorts - all while **learning and improving** from its own performance data.

Unlike simple automation tools, AURA has a **persistent memory** that stores learnings, successful patterns, and insights from every upload. It uses this knowledge to make increasingly better content decisions over time.

```
🧠 AURA Brain Learning System:
   ├── Detects trending topics via Gemini AI
   ├── Searches Reddit for matching viral content  
   ├── Analyzes video performance post-upload
   ├── Identifies patterns in successful content
   ├── Avoids patterns that led to shadow bans
   └── Continuously improves strategy based on data
```

---

## ✨ Features

### 🤖 AI-Powered Content Strategy
- **Gemini 2.5 Flash** integration for trend detection and content ideation
- Virality scoring (0-100) for all detected trends
- AI-generated titles, captions, and hashtags optimized for engagement
- Learns what works and applies those patterns to future content

### 📊 Persistent Learning Memory
- Stores all learnings in `aura_memory.json`
- Tracks successful vs. failed content patterns
- Remembers category performance (which sports do best)
- Maintains upload history with full analytics
- Survives restarts - never loses its knowledge

### 🚫 Shadow Ban Detection
- Automatically checks video performance after 1 hour
- Flags videos with 0 views as potential shadow bans
- Logs patterns that may have triggered the ban
- Avoids repeating problematic content types

### 📱 Dual Platform Upload
- **TikTok** via Selenium automation with cookie auth
- **YouTube Shorts** via YouTube Studio automation
- Toggle platforms with `/dualpost` command
- Automatic retry with exponential backoff

### 📈 Analytics & Reporting
- Fetches TikTok analytics via web scraping
- Reports to Discord in real-time
- Tracks followers, views, likes, engagement
- Daily performance summaries

### 🛡️ Smart Rate Limiting
- Respects platform upload limits
- **Research Mode**: When at upload limit, AURA keeps learning without downloading
- Prevents account bans from over-posting

### 💬 Discord Command Center
- Full control via Discord slash commands
- Real-time logging to multiple channels
- AI thoughts and strategy visible in Discord
- Manual triggers and overrides

### 🔄 Crash Recovery
- Auto-restart on any crash
- State persistence across restarts
- Watchdog for hung processes

---

## 🔧 How It Works

### Content Pipeline

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          AURA CONTENT PIPELINE                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐ │
│   │  🧠 DETECT  │───▶│  🔍 SEARCH  │───▶│  ⬇️ DOWNLOAD │───▶│  🎬 PROCESS │ │
│   │   TRENDS    │    │   CONTENT   │    │   VIDEOS    │    │   SHORTS    │ │
│   └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘ │
│         │                  │                  │                  │          │
│         ▼                  ▼                  ▼                  ▼          │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐ │
│   │ Gemini AI   │    │ Reddit API  │    │ yt-dlp      │    │ MoviePy     │ │
│   │ analyzes    │    │ searches    │    │ downloads   │    │ crops to    │ │
│   │ sports news │    │ by trend    │    │ from Reddit │    │ 9:16 format │ │
│   └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘ │
│                                                                              │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐ │
│   │  🤖 ANALYZE │───▶│  📤 UPLOAD  │───▶│  📊 TRACK   │───▶│  📚 LEARN   │ │
│   │   WITH AI   │    │  DUAL POST  │    │  ANALYTICS  │    │   & ADAPT   │ │
│   └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘ │
│         │                  │                  │                  │          │
│         ▼                  ▼                  ▼                  ▼          │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐ │
│   │ Generates   │    │ TikTok +    │    │ Fetches     │    │ Updates     │ │
│   │ titles,     │    │ YouTube     │    │ views,likes │    │ memory,     │ │
│   │ captions    │    │ Shorts      │    │ via scraper │    │ patterns    │ │
│   └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘ │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Learning Loop

```
┌─────────────────────────────────────────────────────────────────┐
│                    AURA LEARNING LOOP                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   1. UPLOAD VIDEO                                               │
│      └── Record: title, category, hashtags, time                │
│                                                                 │
│   2. WAIT 1+ HOUR                                               │
│      └── Allow time for algorithm to distribute                 │
│                                                                 │
│   3. CHECK ANALYTICS                                            │
│      ├── Views = 0? → 🚫 SHADOW BAN DETECTED                    │
│      │                └── Learn: "Avoid this pattern"           │
│      │                                                          │
│      └── Views > 0? → 📊 ANALYZE PERFORMANCE                    │
│                       ├── Compare to averages                   │
│                       ├── Identify what worked                  │
│                       └── Store as learning                     │
│                                                                 │
│   4. APPLY LEARNINGS                                            │
│      ├── Next trend detection uses memory context               │
│      ├── AI avoids failed patterns                              │
│      └── AI prioritizes successful patterns                     │
│                                                                 │
│   5. REPEAT                                                     │
│      └── Each cycle makes AURA smarter                          │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📦 Installation

### Prerequisites

- Python 3.10+
- Chrome browser (for Selenium)
- FFmpeg
- Discord Bot Token
- Gemini API Key
- TikTok & YouTube accounts

### Quick Start

```bash
# Clone the repository
git clone https://github.com/yourusername/aura.git
cd aura

# Install dependencies
pip install -r requirements.txt

# Copy example env and configure
cp .env.example .env
# Edit .env with your credentials

# Run the bot
python start.py
```

### Environment Variables

Create a `.env` file with:

```env
# Discord
DISCORD_TOKEN=your_discord_bot_token
DISCORD_GUILD_ID=your_server_id

# AI
GEMINI_API_KEY=your_gemini_api_key

# Admin (your Discord user ID)
ADMIN_IDS=123456789012345678
```

---

## ⚙️ Configuration

### config.json

```json
{
    "log_channel": 123456789,
    "upload_tiktok": true,
    "upload_youtube": true,
    "account_created_date": "2024-01-01T00:00:00",
    "favorite_categories": ["nba", "nfl", "soccer", "mma"],
    "min_virality_score": 6,
    "clips_per_cycle": 10,
    "viral_ratio": 1.0
}
```

### Account Age & Rate Limits

AURA automatically adjusts upload frequency based on account age:

| Account Age | Max Uploads/Day | Cooldown |
|-------------|-----------------|----------|
| NEW (0-7 days) | 3 | 4 hours |
| GROWING (7-30 days) | 5 | 3 hours |
| ESTABLISHED (30-90 days) | 8 | 2 hours |
| MATURE (90+ days) | 12 | 1.5 hours |

---

## 💬 Discord Commands

### Platform Commands
| Command | Description |
|---------|-------------|
| `/tiktok-login` | Login to TikTok (saves cookies) |
| `/tiktok-status` | Check TikTok connection |
| `/youtube-login` | Login to YouTube |
| `/youtube-status` | Check YouTube connection |
| `/dualpost` | Toggle TikTok/YouTube posting |

### AI Brain Commands
| Command | Description |
|---------|-------------|
| `/brain` | View AURA Brain status & learnings |
| `/research` | Run AI research mode (analyze patterns) |
| `/analytics` | Fetch TikTok analytics |
| `/sports-research` | Detect current trends |

### Content Commands
| Command | Description |
|---------|-------------|
| `/list-shorts` | View ready-to-upload shorts |
| `/upload-select [n]` | Upload specific short |
| `/test-upload` | Test upload (bypasses limits) |
| `/run-cycle` | Manually trigger content cycle |
| `/upload-now` | Trigger upload loop |

### Status Commands
| Command | Description |
|---------|-------------|
| `/status` | View bot status |
| `/set-account-age [days]` | Set TikTok account age |
| `/reset-counters` | Reset daily upload counters |
| `/help` | Show all commands |

---

## 🏗️ Architecture

### File Structure

```
aura/
├── start.py                  # Main bot entry point
├── factory.py                # Content processing orchestrator
├── aura_memory.json          # Persistent brain memory
├── config.json               # Bot configuration
├── state.json                # Runtime state
│
├── services/
│   ├── aura_brain.py         # AI Brain with learning memory
│   ├── aura_discord.py       # Multi-channel Discord logging
│   ├── tiktok_uploader.py    # TikTok Selenium uploader
│   ├── tiktok_analytics.py   # TikTok analytics scraper
│   ├── youtube_uploader.py   # YouTube Shorts uploader
│   ├── viral_discovery.py    # Reddit content discovery
│   ├── video_processor.py    # Video conversion (9:16)
│   ├── ai_analyzer.py        # Gemini video analysis
│   └── downloader.py         # yt-dlp wrapper
│
├── database/
│   └── db_manager.py         # SQLite clip database
│
├── config/
│   └── settings.py           # Configuration management
│
└── utils/
    └── logger.py             # Logging utilities
```

### Brain Memory Structure

`aura_memory.json`:
```json
{
    "learnings": [
        {
            "timestamp": "2024-01-15T10:30:00",
            "learning_type": "success",
            "category": "nba",
            "content": "NBA buzzer beaters perform 3x better than regular highlights",
            "metrics": {"views": 50000, "engagement": 8.5},
            "confidence": 0.85
        }
    ],
    "successful_patterns": [...],
    "failed_patterns": [...],
    "category_performance": {
        "nba": {"uploads": 45, "total_views": 150000, "avg_engagement": 5.2},
        "nfl": {"uploads": 38, "total_views": 120000, "avg_engagement": 4.8}
    },
    "upload_history": [...],
    "shadow_banned": ["video_id_1", "video_id_2"],
    "total_uploads": 150,
    "total_views": 500000
}
```

---

## 📊 Discord Channel Structure

For best experience, create these channels:

```
#aura-commands   → Main interaction, manual triggers
#aura-logs       → System events, errors, heartbeats
#aura-trends     → Detected trends with virality scores
#aura-brain      → AI reasoning, learnings, insights
#aura-stats      → Performance analytics, daily summaries
```

---

## 🔄 Auto-Restart

### Windows (run-forever.bat)
```batch
@echo off
:loop
echo [%date% %time%] Starting AURA...
python start.py
echo [%date% %time%] AURA stopped! Restarting in 10 seconds...
timeout /t 10
goto loop
```

### Linux (PM2)
```bash
pm2 start ecosystem.config.js
pm2 save
pm2 startup
```

---

## 🛡️ Safety Features

- **Rate Limiting**: Respects platform limits to prevent bans
- **Research Mode**: When at upload limit, keeps learning without action
- **Shadow Ban Detection**: Identifies and learns from shadow banned content
- **Crash Recovery**: Auto-restarts with state persistence
- **Memory Watchdog**: Prevents memory leaks

---

## ⚠️ Disclaimer

This tool is for educational purposes. Use responsibly and in accordance with platform Terms of Service. Automated posting may violate platform rules. The authors are not responsible for any account suspensions or bans.

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

---

<p align="center">
  <strong> ❤️ </strong>
</p>
