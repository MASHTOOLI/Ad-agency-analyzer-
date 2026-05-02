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

    def analyze_ads(self, ads_data):
        ads_json = json.dumps(ads_data) if isinstance(ads_data, (dict, list)) else ads_data

        prompt = (f"""Analyze these Facebook scraped ads for me and tell me about their strategy they are competitor of ours : "
                   -how they take shots
                   -what hook they are using 
                   -how to compete with their ads 
                    {ads_json}""")

        try:
            response = self.client.models.generate_content(
                model=self.model_id,
                contents=prompt
            )
            return response.text
        except Exception as e:
            return f"Service Error: {str(e)}"

service = AIService()
print(service.analyze_ads("pass"))