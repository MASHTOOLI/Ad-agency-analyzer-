from apify_client import ApifyClient

class ScraperService:
    def __init__(self, client: ApifyClient):
        self.client = client

    async def scrape_ads(self, search_term: str, limit: int = 30):
        run_input = {
            "startUrls": [
                {"url": f"https://www.facebook.com/ads/library/?q={search_term}"}
            ],
            "maxItems": limit
        }

        actor_call = await self.client.actor(
            "curious_coder/facebook-ads-library-scraper"
        ).call(run_input=run_input)

        dataset = self.client.dataset(actor_call["defaultDatasetId"])

        items = []
        async for item in dataset.iterate_items():
            items.append(item)
            if len(items) >= limit:
                break

        return items