import google.generativeai as genai
import os
import json
import re
import time
from app.schemas.project import VideoProject, ScriptScene, SceneBlueprint

class ScriptWriterAgent:
    def __init__(self):
        api_key = os.getenv("GOOGLE_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash')

    async def generate_script(self, project: VideoProject) -> VideoProject:
        print(f"✍️  Writer Agent starting. Scenes to write: {len(project.blueprint)}")
        
        # Style Analysis
        style_guide = "Tone: Expert, Instructional, Clear."
        if project.reference_script:
            style_guide = await self._analyze_style(project.reference_script)

        previous_context = "Start of video."
        final_scenes = []

        for plan in project.blueprint:
            print(f"   --> Writing Scene {plan.scene_number}: {plan.section_type}...")
            time.sleep(2) 
            
            scene = await self._write_single_scene(plan, project, previous_context, style_guide)
            final_scenes.append(scene)
            
            dialogue_snippet = (scene.audio_dialogue or "")[:150]
            previous_context = f"Scene {plan.scene_number} covered: {dialogue_snippet}..."

        project.final_script = final_scenes
        return project

    async def _analyze_style(self, script_text: str) -> str:
        prompt = f"""
        Analyze the teaching style of this script.
        SCRIPT SNIPPET: {script_text[:1000]}
        OUTPUT: "Tone: [Adjectives]. Rule: [Instruction]"
        """
        try:
            response = self.model.generate_content(prompt)
            return response.text.strip()
        except:
            return "Tone: Helpful and detailed."

    def _extract_first_json_object(self, text: str):
        """
        Robustly finds the first valid JSON object { ... } in a string.
        """
        try:
            start = text.find('{')
            if start == -1: return text
            
            brace_count = 0
            in_string = False
            escape = False
            
            for i in range(start, len(text)):
                char = text[i]
                if escape:
                    escape = False
                    continue
                if char == '\\':
                    escape = True
                    continue
                if char == '"':
                    in_string = not in_string
                    continue
                if not in_string:
                    if char == '{':
                        brace_count += 1
                    elif char == '}':
                        brace_count -= 1
                    if brace_count == 0:
                        return text[start : i+1]
            return text[start:]
        except:
            return text

    async def _write_single_scene(self, plan: SceneBlueprint, project: VideoProject, context: str, style_guide: str) -> ScriptScene:
        min_words = int(plan.duration_sec * 2.5)
        
        # Budget-Aware Location Logic
        location_instruction = "Since the budget is $0, suggest FREE locations (Public park, Home office, White wall)."
        if project.budget_limit > 50:
            location_instruction = "Suggest GENERIC accessible locations (e.g., 'A quiet corner in a coffee shop', 'A classic diner booth'). Do NOT name specific real-world venues."

        prompt = f"""
        You are an Expert YouTube Creator.
        PROJECT: {project.topic}
        BUDGET: ${project.budget_limit}
        
        TASK: Write Scene {plan.scene_number} ({plan.section_type}).
        DURATION: {plan.duration_sec} seconds.
        
        STYLE GUIDE: {style_guide}
        
        REQUIREMENTS:
        1. **Script:** Write at least {min_words} words of spoken dialogue.
        2. **Visuals:** {location_instruction}. Describe clearly.
        3. **AI PROMPT (NEW):** Write a highly detailed, cinematic prompt for Google Veo/Sora to generate this exact scene. Include lighting, camera movement, and style keywords (e.g., "4k, cinematic lighting, slow pan").
        
        GOAL: {plan.goal}
        PREVIOUS CONTEXT: {context}
        
        OUTPUT FORMAT (JSON ONLY):
        {{
            "visual_cue": "Specific visual instructions including location suggestion",
            "audio_dialogue": "The full, detailed spoken script.",
            "technical_note": "Pacing/Camera note",
            "ai_prompt": "Cinematic shot of... [The AI generation prompt]"
        }}
        """
        
        try:
            response = self.model.generate_content(prompt)
            json_text = self._extract_first_json_object(response.text.strip())
            data = json.loads(json_text)
            
            if isinstance(data, list): data = data[0] if data else {}

            return ScriptScene(
                scene_number=plan.scene_number,
                visual_cue=str(data.get("visual_cue") or "Visuals"),
                audio_dialogue=str(data.get("audio_dialogue") or "Audio"), 
                technical_note=str(data.get("technical_note") or ""),
                # --- CAPTURE THE NEW PROMPT ---
                ai_prompt=str(data.get("ai_prompt") or "Create a cinematic video of this scene.")
            )
        except Exception as e:
            print(f"⚠️ Error writing scene {plan.scene_number}: {e}")
            return ScriptScene(
                scene_number=plan.scene_number,
                visual_cue="Error generating visuals", 
                audio_dialogue=f"[Error: {e}]. Please regenerate.", 
                technical_note="Error",
                ai_prompt=""
            )