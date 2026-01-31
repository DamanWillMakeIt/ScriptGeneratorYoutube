import google.generativeai as genai
import os
import json
from datetime import datetime, timezone
from typing import List, Dict
from app.services.serper_api import SerperService
from app.services.yt_service import YouTubeService

class TrendHunterAgent:
    def __init__(self):
        # Configure Gemini
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            print("⚠️ GOOGLE_API_KEY missing. Agent will fail.")
        else:
            genai.configure(api_key=api_key)
        
        self.model = genai.GenerativeModel('gemini-2.0-flash')
        self.serper = SerperService()
        self.youtube = YouTubeService()

    def _calculate_velocity(self, stats: dict) -> float:
        """Calculates Views Per Hour (VPH)."""
        if not stats:
            return 0.0
            
        # Parse YouTube date format: 2025-01-20T10:00:00Z
        try:
            pub_date = datetime.strptime(stats['published_at'], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            
            hours_alive = (now - pub_date).total_seconds() / 3600
            
            if hours_alive < 1:
                hours_alive = 1 # Avoid division by zero
                
            velocity = stats['view_count'] / hours_alive
            return round(velocity, 2)
        except Exception as e:
            print(f"Error calc velocity: {e}")
            return 0.0

    async def find_viral_topic(self, niche: str) -> Dict:
        print(f"🕵️  Hunting trends for niche: {niche}...")
        
        # 1. Get raw signals
        raw_signals = self.serper.find_trending_topics(niche)
        if not raw_signals:
            print("⚠️ No signals found. Using generic fallback.")
            raw_signals = [f"News in {niche}", f"Trending {niche} topics"]
            
        # 2. Gemini: Convert Noise -> Keywords + Titles
        signals_text = "\n".join(raw_signals[:10])
        
        prompt = f"""
        You are a YouTube Strategist.
        Analyze these trends about '{niche}':
        {signals_text}
        
        Identify 3 high-potential video angles.
        Return a JSON List of objects. 
        
        Format:
        [
            {{
                "title": "The Clickbaity Video Title",
                "search_query": "Short Broad Keywords" 
            }}
        ]
        
        Rule: "search_query" must be short (2-4 words) to find MANY videos.
        Example: If title is "Why AI Agents Will Replace Devs in 2025", search_query should be "AI Agents 2025".
        Return ONLY the raw JSON.
        """
        
        try:
            response = self.model.generate_content(prompt)
            cleaned_text = response.text.strip().replace("```json", "").replace("```", "")
            candidates = json.loads(cleaned_text)
        except Exception as e:
            print(f"⚠️ AI Generation error: {e}")
            candidates = [{"title": f"Trends in {niche}", "search_query": niche}]
            
        print(f"🤖 AI suggested {len(candidates)} angles. Validating...")

        # 3. Validate against YouTube (True Velocity)
        best_candidate = None
        highest_velocity = -1.0
        winning_competitors = []

        for item in candidates:
            topic = item['title']
            query = item['search_query']
            
            print(f"   --> Checking Query: '{query}' (for '{topic}')")
            videos = self.youtube.search_videos(query, max_results=5) # increased to 5
            
            avg_velocity = 0
            valid_videos = 0
            current_competitors = []
            
            for vid in videos:
                stats = self.youtube.get_video_stats(vid['id'])
                velocity = self._calculate_velocity(stats)
                
                # Debug print to see what's happening
                # print(f"      - Vid: {stats.get('view_count')} views / {velocity} VPH")
                
                if velocity > 0:
                    avg_velocity += velocity
                    valid_videos += 1
                    current_competitors.append(f"https://www.youtube.com/watch?v={vid['id']}")

            # Calculate Average Velocity of the top results
            if valid_videos > 0:
                final_score = avg_velocity / valid_videos
            else:
                final_score = 0

            print(f"      = Score (Avg VPH): {final_score:.2f}")

            if final_score > highest_velocity:
                highest_velocity = final_score
                best_candidate = topic
                # Sort competitors by who has the most views (simple heuristic for the list)
                winning_competitors = current_competitors[:3]

        return {
            "topic": best_candidate,
            "viral_score": highest_velocity,
            "competitors": winning_competitors
        }