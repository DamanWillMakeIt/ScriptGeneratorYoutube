from dotenv import load_dotenv
import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from app.agents.producer import ProducerAgent

load_dotenv()

app = FastAPI(
    title="The Architect API",
    description="AI Agent that finds viral trends and generates shooting scripts.",
    version="1.0.0"
)

# --- Request Model ---
class GenerateRequest(BaseModel):
    niche: str
    budget: float = 0.0
    duration_minutes: float = 1.0 

@app.post("/api/v1/generate")
async def generate_video_plan(request: GenerateRequest):
    try:
        agent = ProducerAgent()
        
        # 1. Run the Pipeline (Returns a URL string now)
        result_url = await agent.produce_video_plan(
            niche=request.niche, 
            budget=request.budget,
            duration=request.duration_minutes
        )
        
        if not result_url:
            raise HTTPException(status_code=500, detail="Generation failed.")

        # 2. Return JSON with the link
        return {
            "status": "success",
            "topic": request.niche,
            "download_url": result_url
        }

    except Exception as e:
        print(f"❌ Server Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
def health_check():
    return {"status": "The Architect is Online 🏛️"}