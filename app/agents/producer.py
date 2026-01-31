import google.generativeai as genai
import os
import json
from typing import Optional

# Import all our tools
from app.agents.trend_hunter import TrendHunterAgent
from app.agents.script_writer import ScriptWriterAgent
from app.services.script_fetcher import ScriptFetcher
from app.services.budget_calc import BudgetService
from app.services.pdf_gen import PDFService
from app.services.upload_service import UploadService
from app.schemas.project import VideoProject, SceneBlueprint

class ProducerAgent:
    def __init__(self):
        self.trend_agent = TrendHunterAgent()
        self.writer_agent = ScriptWriterAgent()
        self.fetcher = ScriptFetcher()
        self.budget_service = BudgetService()
        self.pdf_service = PDFService()
        self.upload_service = UploadService()
        
        api_key = os.getenv("GOOGLE_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash')

    async def produce_video_plan(self, niche: str, budget: float, duration: float) -> str:
        print(f"🎬 PRODUCER STARTED: Niche={niche}, Budget=${budget}, Duration={duration}min")
        
        # --- PHASE 1: DISCOVERY ---
        trend_data = await self.trend_agent.find_viral_topic(niche)
        topic = trend_data.get("topic", niche)
        competitors = trend_data.get("competitors", [])
        
        print(f"✅ Topic Selected: {topic}")

        # --- PHASE 2: RESEARCH ---
        reference_script = ""
        if competitors:
            print(f"👀 Analyzing Competitor: {competitors[0]}")
            try:
                fetched_text = self.fetcher.fetch_transcript(competitors[0])
                if fetched_text:
                    reference_script = fetched_text[:5000]
                else:
                    print("⚠️ Transcript unavailable.")
            except Exception as e:
                print(f"⚠️ Transcript error: {e}")
                
        # --- PHASE 3: PLANNING ---
        print("🧠 Generative Blueprint...")
        
        project = VideoProject(
            topic=topic,
            niche=niche,
            budget_limit=budget,
            target_duration=duration,
            competitor_urls=competitors,
            reference_script=reference_script 
        )
        
        project.budget_plan = self.budget_service.calculate_budget(budget)
        project.blueprint = await self._generate_blueprint(project, reference_script)
        
        # --- PHASE 4: EXECUTION ---
        print(f"✍️  Writing Script ({len(project.blueprint)} scenes)...")
        project = await self.writer_agent.generate_script(project)
        
        # --- PHASE 5: PUBLISHING ---
        print("🖨️  Generating PDF...")
        safe_name = "".join([c if c.isalnum() else "_" for c in topic])[:30]
        filename = f"script_{safe_name}.pdf"
        
        local_path = self.pdf_service.create_shooting_script(project, filename=filename)
        
        # Upload
        public_url = self.upload_service.upload_pdf(local_path, filename)
        
        if public_url and os.path.exists(local_path):
            os.remove(local_path)
            print("🧹 Local file cleaned up.")
            return public_url
            
        print("⚠️ Upload failed, returning local path.")
        return local_path

    def _extract_json_list(self, text: str):
        """Robustly extracts a JSON list [...] from text."""
        try:
            start = text.find('[')
            end = text.rfind(']') + 1
            if start != -1 and end != -1:
                return text[start:end]
            return text
        except:
            return text

    async def _generate_blueprint(self, project: VideoProject, ref_script: str) -> list[SceneBlueprint]:
        # Target ~1 scene per 45s (min 5 scenes)
        target_scenes = max(5, int(project.target_duration * 1.5)) 
        
        prompt = f"""
        You are a YouTube Producer. Plan a video structure for:
        Topic: {project.topic}
        Target Duration: {project.target_duration} minutes.
        Budget: ${project.budget_limit}
        
        Competitor Script Analysis:
        {ref_script[:1000]}...
        
        TASK: Create a {target_scenes}-Scene Blueprint.
        
        Output JSON List of objects ONLY:
        [
            {{
                "scene_number": 1,
                "section_type": "Hook",
                "goal": "Grab attention",
                "visual_style": "High energy",
                "duration_sec": 30
            }}
        ]
        """
        try:
            response = self.model.generate_content(prompt)
            # 1. Clean format (Remove ```json)
            raw_text = response.text.strip().replace("```json", "").replace("```", "")
            
            # 2. Extract strictly the List part [...]
            json_text = self._extract_json_list(raw_text)
            
            # 3. Parse with JSON (Safer than eval)
            data = json.loads(json_text)
            
            blueprint = []
            for item in data:
                blueprint.append(SceneBlueprint(**item))
            return blueprint
            
        except Exception as e:
            print(f"⚠️ Blueprint error: {e}")
            # Fallback
            return [SceneBlueprint(scene_number=1, section_type="Hook", goal="Intro", visual_style="Face cam", duration_sec=30)]