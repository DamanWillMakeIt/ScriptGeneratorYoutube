from pydantic import BaseModel, Field
from typing import List, Optional, Literal

# --- 1. BUDGET & FINANCE ---
class CostItem(BaseModel):
    item: str = Field(..., description="Expense name (e.g., 'Stock Footage')")
    estimated_cost: float = Field(..., description="Cost in USD")
    category: str = Field(..., description="Visual, Audio, Location, or Software")
    is_essential: bool = True

class BudgetPlan(BaseModel):
    total_budget: float
    currency: str = "USD"
    breakdown: List[CostItem] = []
    recommendations: List[str] = Field(..., description="Cost-saving tips")

# --- 2. SCENE ARCHITECTURE ---
class SceneBlueprint(BaseModel):
    """The High-Level Plan for a scene."""
    scene_number: int
    section_type: str
    goal: str = Field(..., description="Retention goal (e.g., 'Create Curiosity')")
    visual_style: str = Field(..., description="Visual direction based on budget")
    duration_sec: int

class ScriptScene(BaseModel):
    """The Written Content."""
    scene_number: int
    visual_cue: str = Field(..., description="Camera/Editor instructions")
    audio_dialogue: str = Field(..., description="Spoken word")
    technical_note: Optional[str] = None
    # --- NEW FIELD FOR VEO/SORA ---
    ai_prompt: Optional[str] = Field(None, description="Prompt for Veo/Sora/Runway")

# --- 3. THE MASTER OBJECT ---
class VideoProject(BaseModel):
    """The Context Object passed between agents."""
    # User Input
    topic: str
    niche: str
    budget_limit: float
    target_duration: float = 1.0
    
    # Research (Agent 1)
    competitor_urls: List[str] = []
    reference_script: Optional[str] = "" 
    
    # Planning (Agent 2)
    blueprint: List[SceneBlueprint] = []
    budget_plan: Optional[BudgetPlan] = None
    
    # Execution (Agent 3)
    final_script: List[ScriptScene] = []