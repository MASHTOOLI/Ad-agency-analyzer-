import google.generativeai as genai
import os

class AIService:
    def __init__(self):
        genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
        self.model = genai.GenerativeModel("gemini-pro")

    def analyze_ads(self, ads_json):
        prompt = f"""
Analyze the following Facebook ads data and provide:

- insights
- competitor strategies
- target audience
- recommendations

Data:
{ads_json}
"""

        response = self.model.generate_content(prompt)
        return response.text