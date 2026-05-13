import os
import json
from pathlib import Path
from dotenv import load_dotenv
from google import genai


class AIService:
    def __init__(self):
        env_path = Path(__file__).resolve().parent.parent.parent / ".env"
        load_dotenv(dotenv_path=env_path)

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY missing from .env")

        # The new SDK uses a Client object
        self.client = genai.Client(api_key=api_key)

        self.model_id = "gemini-3-flash-preview"

    def analyze_ads(self, brand: str, ads_data: list):
        ads_json = json.dumps(ads_data) if isinstance(ads_data, (dict, list)) else ads_data

        prompt = f"""
You are a top-tier digital marketing strategist. I will provide you with data about scraped Facebook ads for a competitor brand named "{brand}".
If the ad data is empty or generic, use your general knowledge about this brand's typical advertising to infer a strategy.

Return a RAW JSON object (no markdown blocks, no ```json) strictly following this exact structure:
{{
  "weaknesses": [
    {{
      "icon": "⚠️",
      "bg": "rgba(239,68,68,0.15)",
      "title": "Weakness Title 1",
      "desc": "Description of the weakness"
    }},
    {{
      "icon": "★",
      "bg": "rgba(16,185,129,0.15)",
      "title": "Weakness Title 2",
      "desc": "Description of the weakness"
    }}
  ],
  "pitch": "A professional 2-3 paragraph pitch explaining how our agency can outperform their current strategy. Focus on how they take shots, what hooks they use, and how to beat them."
}}

Here is the ads data:
{ads_json}
"""

        try:
            response = self.client.models.generate_content(
                model=self.model_id,
                contents=prompt
            )
            # Remove potential markdown formatting if the model disobeys
            clean_text = response.text.replace("```json", "").replace("```", "").strip()
            return json.loads(clean_text)
        except Exception as e:
            print(f"AI Service Error: {str(e)}")
            return None

service = AIService()