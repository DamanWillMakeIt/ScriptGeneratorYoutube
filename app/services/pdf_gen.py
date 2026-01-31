from fpdf import FPDF
import os
from app.schemas.project import VideoProject

# --- Custom PDF Class for Watermark ---
class ScriptPDF(FPDF):
    def footer(self):
        # 1. Position cursor at 1.5 cm from bottom
        self.set_y(-15)
        
        # 2. Add Page Number (Center)
        self.set_font('Arial', 'I', 8)
        self.set_text_color(128)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

        # 3. Add Logo (Bottom Right)
        logo_path = "ondemand.svg" 
        if os.path.exists(logo_path):
            self.image(logo_path, x=170, y=270, w=30)

class PDFService:
    def sanitize(self, text: str) -> str:
        """Removes special characters that crash standard PDF fonts."""
        if not text:
            return ""
        text = text.replace('“', '"').replace('”', '"').replace('’', "'")
        return text.encode('latin-1', 'replace').decode('latin-1')

    def get_estimated_lines(self, pdf, text, width, font_family="Arial", font_size=9, style=""):
        """Calculates exact line count with a SAFETY BUFFER."""
        if not text:
            return 0
        
        pdf.set_font(font_family, style, font_size)
        
        # --- FIX 1: PARANOID WIDTH ---
        # We subtract 2mm from the width to force the estimator to assume 
        # lines wrap earlier than they actually do. This prevents under-counting.
        safe_width = width - 2 
        
        lines = 0
        for paragraph in text.split('\n'):
            if not paragraph:
                lines += 1
                continue
            words = paragraph.split(' ')
            current_line_w = 0
            lines += 1 
            for word in words:
                word_w = pdf.get_string_width(word + " ")
                if current_line_w + word_w > safe_width:
                    lines += 1
                    current_line_w = word_w
                else:
                    current_line_w += word_w
        return lines

    def create_shooting_script(self, project: VideoProject, filename="shooting_script.pdf"):
        pdf = ScriptPDF()
        pdf.set_auto_page_break(auto=False)
        pdf.add_page()
        
        # --- TITLE HEADER ---
        pdf.set_font("Arial", "B", 20)
        pdf.multi_cell(0, 10, self.sanitize(f"PROJECT: {project.topic}"), align="C")
        pdf.ln(5)
        
        pdf.set_font("Arial", "", 10)
        pdf.cell(0, 10, self.sanitize(f"Duration: {project.target_duration} min | Niche: {project.niche}"), ln=True, align="C")
        pdf.ln(5)

        # --- BUDGET ---
        if project.budget_plan:
            pdf.set_font("Arial", "B", 12)
            pdf.cell(0, 10, "Budget Breakdown:", ln=True)
            pdf.set_font("Arial", "", 10)
            for item in project.budget_plan.breakdown:
                text = f"- {item.item}: ${item.estimated_cost}"
                pdf.cell(0, 6, self.sanitize(text), ln=True)
            pdf.ln(10)

        # --- TABLE CONFIG ---
        pdf.set_font("Arial", "B", 10)
        w_sc = 15
        w_vis = 85
        w_aud = 90
        
        # Header
        pdf.set_fill_color(230, 230, 230)
        pdf.cell(w_sc, 8, "Sc#", 1, 0, 'C', 1)
        pdf.cell(w_vis, 8, "Visual Cue & AI Prompt", 1, 0, 'C', 1)
        pdf.cell(w_aud, 8, "Audio / Dialogue", 1, 1, 'C', 1)
        pdf.ln()

        # --- ROWS ---
        page_height = 265 
        
        for scene in project.final_script:
            # 1. Prepare Content
            txt_vis = self.sanitize(scene.visual_cue)
            txt_prompt = self.sanitize(f"🤖 VEO PROMPT: {scene.ai_prompt}")
            txt_aud = self.sanitize(scene.audio_dialogue)
            
            # 2. Calculate Heights (With Safety Margins)
            
            # Visual Column: Main Text (Arial 9)
            lines_vis_main = self.get_estimated_lines(pdf, txt_vis, w_vis, "Arial", 9, "")
            
            # Visual Column: AI Prompt (Courier 8)
            # --- FIX 2: Treat Courier width strictly ---
            lines_vis_prompt = self.get_estimated_lines(pdf, txt_prompt, w_vis - 4, "Courier", 8, "")
            
            # Audio Column (Arial 9)
            lines_aud = self.get_estimated_lines(pdf, txt_aud, w_aud, "Arial", 9, "")
            
            # --- FIX 3: GENEROUS HEIGHT CALCULATION ---
            # 5mm per line for standard text
            # 5mm per line for prompt (increased from 4)
            # +8mm fixed padding (increased from 6)
            h_vis_total = (lines_vis_main * 5) + (lines_vis_prompt * 5) + 8
            
            # Audio Height
            h_aud_total = (lines_aud * 5) + 6
            
            # The final row height is the MAX of these two
            row_height = max(h_vis_total, h_aud_total)
            
            # 3. Check Page Break
            if pdf.get_y() + row_height > page_height:
                pdf.add_page()
                pdf.set_font("Arial", "B", 10)
                pdf.set_fill_color(230, 230, 230)
                pdf.cell(w_sc, 8, "Sc#", 1, 0, 'C', 1)
                pdf.cell(w_vis, 8, "Visual Cue & AI Prompt", 1, 0, 'C', 1)
                pdf.cell(w_aud, 8, "Audio / Dialogue", 1, 1, 'C', 1)
                pdf.ln()

            x_start = pdf.get_x()
            current_y = pdf.get_y()
            
            # --- DRAW COLUMNS ---
            
            # Col 1: Scene Num
            pdf.rect(x_start, current_y, w_sc, row_height)
            pdf.set_font("Arial", "B", 10)
            pdf.set_xy(x_start, current_y)
            pdf.multi_cell(w_sc, row_height, str(scene.scene_number), border=0, align='C')
            
            # Col 2: Visuals + AI Prompt
            pdf.set_xy(x_start + w_sc, current_y)
            pdf.rect(pdf.get_x(), current_y, w_vis, row_height)
            
            # Part A: Main Visual
            pdf.set_font("Arial", "", 9)
            pdf.multi_cell(w_vis, 5, txt_vis, border=0, align='L')
            
            # Part B: AI Prompt (Embedded Gray Box)
            if scene.ai_prompt:
                # Move cursor down based on how much space Part A actually took
                # We re-calculate Y position based on lines used
                current_y_pos = pdf.get_y()
                
                # Add a tiny gap
                pdf.set_xy(x_start + w_sc + 2, current_y_pos + 2) 
                
                pdf.set_font("Courier", "", 8)
                pdf.set_text_color(80, 80, 80) 
                
                # Use slightly smaller width for padding look
                pdf.multi_cell(w_vis - 4, 5, txt_prompt, border=0, align='L')
                
                pdf.set_text_color(0, 0, 0)
            
            # Col 3: Audio
            pdf.set_xy(x_start + w_sc + w_vis, current_y)
            pdf.rect(pdf.get_x(), current_y, w_aud, row_height)
            pdf.set_font("Arial", "", 9)
            pdf.multi_cell(w_aud, 5, txt_aud, border=0, align='L')
            
            # Move cursor for next row
            pdf.set_xy(x_start, current_y + row_height)

        pdf.output(filename)
        return filename