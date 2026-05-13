import os
from apify_client import ApifyClientAsync
from dotenv import load_dotenv
from pathlib import Path

env_path = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

class ScraperService:
    def __init__(self):
        self.token = os.getenv("APIFY_API_TOKEN")
        self.client = ApifyClientAsync(self.token) if self.token else None

    async def scrape_ads(self, page_url: str, limit: int = 15):
        if not self.client:
            print("No APIFY_API_TOKEN provided. Skipping real scrape.")
            return []

        run_input = {
            "urls": [{"url": page_url}],
            "limitPerSource": limit
        }

        try:
            actor_call = await self.client.actor("curious_coder/facebook-ads-library-scraper").call(run_input=run_input)
            dataset = self.client.dataset(actor_call["defaultDatasetId"])

            items = []
            async for item in dataset.iterate_items():
                items.append(item)
                if len(items) >= limit:
                    break
            return items
        except Exception as e:
            print(f"Scraper error: {str(e)}")
            return []

service = ScraperService()
