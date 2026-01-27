"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║   SPORTS NEWS RESEARCHER - Gemini AI Powered                                  ║
║   ─────────────────────────────────────────────────────────────────────────── ║
║   Researches trending sports news • Suggests viral content ideas              ║
║   Reports insights to Discord • Guides content discovery                      ║
╚═══════════════════════════════════════════════════════════════════════════════╝
"""

import os
import json
from datetime import datetime
from typing import List, Dict, Optional, Any
from dataclasses import dataclass

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


@dataclass
class SportsInsight:
    """A sports news insight from Gemini"""
    topic: str
    sport: str
    why_viral: str
    search_terms: List[str]
    hashtags: List[str]
    urgency: str  # "breaking", "trending", "evergreen"
    

@dataclass  
class SportsReport:
    """Full sports research report"""
    timestamp: datetime
    insights: List[SportsInsight]
    top_stories: List[str]
    recommended_categories: List[str]
    summary: str


class SportsNewsResearcher:
    """
    Uses Gemini AI to research trending sports news and suggest content ideas.
    """
    
    RESEARCH_PROMPT = """You are a sports content strategist for a TikTok account focused on sports highlights.

Your job is to identify what's TRENDING RIGHT NOW in sports that would make great viral TikTok content.

Think about:
1. What games happened in the last 24 hours?
2. What players are trending?
3. What controversial moments occurred?
4. What records were broken?
5. What upcoming events are people hyped about?

Current date: {date}

Provide your analysis as JSON:
{{
    "top_stories": [
        "Brief description of top story 1",
        "Brief description of top story 2",
        "Brief description of top story 3"
    ],
    "insights": [
        {{
            "topic": "Specific topic/event",
            "sport": "nba/nfl/soccer/mma/etc",
            "why_viral": "Why this would go viral",
            "search_terms": ["term1", "term2", "term3"],
            "hashtags": ["hashtag1", "hashtag2"],
            "urgency": "breaking/trending/evergreen"
        }}
    ],
    "recommended_categories": ["nba", "nfl", "soccer"],
    "summary": "2-3 sentence summary of what to focus on today"
}}

Focus on content that:
- Has highlight/clip potential (dunks, goals, knockouts, catches)
- Is controversial or surprising
- Features popular athletes
- Had big reactions from fans

Respond with ONLY the JSON, no other text."""

    CAPTION_PROMPT = """You are a viral TikTok caption writer for sports content.

Sport: {sport}
Topic: {topic}
Original Title: {title}

Write a caption that will maximize engagement. Rules:
- Max 100 characters
- Use 1-2 emojis strategically
- Create FOMO or excitement
- Be authentic, not clickbaity
- Reference the specific sport/player if relevant

Also suggest 5 relevant hashtags (without # symbol).

Respond as JSON only:
{{"caption": "your caption", "hashtags": ["tag1", "tag2", "tag3", "tag4", "tag5"]}}"""

    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        self.model = None
        self._setup()
        self.last_report: Optional[SportsReport] = None
    
    def _setup(self):
        if not GEMINI_AVAILABLE or not self.api_key:
            return
        try:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-2.5-flash')
        except Exception as e:
            print(f"[SportsResearcher] Setup error: {e}")
    
    @property
    def is_available(self) -> bool:
        return self.model is not None
    
    def research_trending(self) -> Optional[SportsReport]:
        """
        Research current trending sports topics.
        Returns a SportsReport with insights and recommendations.
        """
        if not self.model:
            return None
        
        try:
            prompt = self.RESEARCH_PROMPT.format(
                date=datetime.now().strftime("%A, %B %d, %Y")
            )
            
            response = self.model.generate_content(prompt)
            text = response.text.strip()
            
            # Extract JSON
            if '```' in text:
                text = text.split('```')[1].replace('json', '').strip()
            
            data = json.loads(text)
            
            # Parse insights
            insights = []
            for item in data.get('insights', []):
                insights.append(SportsInsight(
                    topic=item.get('topic', ''),
                    sport=item.get('sport', ''),
                    why_viral=item.get('why_viral', ''),
                    search_terms=item.get('search_terms', []),
                    hashtags=item.get('hashtags', []),
                    urgency=item.get('urgency', 'trending')
                ))
            
            report = SportsReport(
                timestamp=datetime.now(),
                insights=insights,
                top_stories=data.get('top_stories', []),
                recommended_categories=data.get('recommended_categories', []),
                summary=data.get('summary', '')
            )
            
            self.last_report = report
            return report
            
        except Exception as e:
            print(f"[SportsResearcher] Research error: {e}")
            return None
    
    def get_search_terms_for_category(self, category: str) -> List[str]:
        """Get AI-suggested search terms for a category based on current news."""
        if not self.last_report:
            return []
        
        terms = []
        for insight in self.last_report.insights:
            if insight.sport.lower() == category.lower():
                terms.extend(insight.search_terms)
        
        return list(set(terms))[:10]
    
    def optimize_caption(self, title: str, sport: str = "sports", topic: str = "") -> Dict[str, Any]:
        """Generate an optimized caption for sports content."""
        if not self.model:
            return {
                'caption': title[:100],
                'hashtags': ['fyp', 'sports', 'viral', sport]
            }
        
        try:
            prompt = self.CAPTION_PROMPT.format(
                sport=sport,
                topic=topic or "general sports highlight",
                title=title
            )
            
            response = self.model.generate_content(prompt)
            text = response.text.strip()
            
            if '```' in text:
                text = text.split('```')[1].replace('json', '').strip()
            
            return json.loads(text)
            
        except Exception as e:
            print(f"[SportsResearcher] Caption error: {e}")
            return {
                'caption': title[:100],
                'hashtags': ['fyp', 'sports', 'viral', sport]
            }
    
    def format_discord_report(self, report: SportsReport = None) -> str:
        """Format a report for Discord."""
        report = report or self.last_report
        if not report:
            return "❌ No research data available"
        
        lines = [
            "# 🏆 Sports Intelligence Report",
            f"*Generated: {report.timestamp.strftime('%Y-%m-%d %H:%M')}*",
            "",
            "## 📰 Top Stories",
        ]
        
        for i, story in enumerate(report.top_stories[:5], 1):
            lines.append(f"{i}. {story}")
        
        lines.extend([
            "",
            "## 🎯 Viral Opportunities",
        ])
        
        for insight in report.insights[:5]:
            emoji = {"breaking": "🔴", "trending": "🔥", "evergreen": "🌲"}.get(insight.urgency, "📌")
            lines.append(f"### {emoji} {insight.topic}")
            lines.append(f"**Sport:** {insight.sport.upper()}")
            lines.append(f"**Why Viral:** {insight.why_viral}")
            lines.append(f"**Search:** `{', '.join(insight.search_terms[:3])}`")
            lines.append(f"**Tags:** #{' #'.join(insight.hashtags[:4])}")
            lines.append("")
        
        lines.extend([
            "## 📊 Recommended Focus",
            f"Categories: **{', '.join(report.recommended_categories)}**",
            "",
            f"## 💡 Summary",
            report.summary
        ])
        
        return '\n'.join(lines)
    
    def format_discord_embed_data(self, report: SportsReport = None) -> Dict:
        """Format report data for Discord embed."""
        report = report or self.last_report
        if not report:
            return {}
        
        # Top insights for embed fields
        fields = []
        
        # Top stories field
        stories_text = '\n'.join([f"• {s[:60]}..." if len(s) > 60 else f"• {s}" 
                                  for s in report.top_stories[:3]])
        fields.append({
            "name": "📰 Top Stories",
            "value": stories_text or "No stories",
            "inline": False
        })
        
        # Viral opportunities
        for insight in report.insights[:3]:
            emoji = {"breaking": "🔴", "trending": "🔥", "evergreen": "🌲"}.get(insight.urgency, "📌")
            fields.append({
                "name": f"{emoji} {insight.sport.upper()}: {insight.topic[:30]}",
                "value": f"{insight.why_viral[:100]}\n**Search:** {', '.join(insight.search_terms[:2])}",
                "inline": True
            })
        
        # Recommendations
        fields.append({
            "name": "🎯 Focus Categories",
            "value": ', '.join(report.recommended_categories) or "General sports",
            "inline": False
        })
        
        return {
            "title": "🏆 Sports Intelligence Report",
            "description": report.summary,
            "color": 0x00f2ea,  # TikTok cyan
            "fields": fields,
            "footer": f"Generated {report.timestamp.strftime('%H:%M')}"
        }


# Singleton instance
_researcher = None

def get_researcher() -> SportsNewsResearcher:
    """Get or create the sports researcher singleton."""
    global _researcher
    if _researcher is None:
        _researcher = SportsNewsResearcher()
    return _researcher


if __name__ == "__main__":
    print("🏆 Testing Sports News Researcher...")
    
    researcher = SportsNewsResearcher()
    
    if not researcher.is_available:
        print("❌ Gemini not available")
        exit(1)
    
    print("\n📡 Researching trending sports...")
    report = researcher.research_trending()
    
    if report:
        print("\n" + researcher.format_discord_report(report))
    else:
        print("❌ Research failed")
