import os
from apify_client import ApifyClient
from dotenv import load_dotenv


def main():
    # 1. Load token from .env (better than hardcoding!)
    load_dotenv()
    token = os.getenv("APIFY_TOKEN") or "apify_api_dffZFizYMipznr9L0kEEMBgoIeQ73Z2ojmsu"

    client = ApifyClient(token)

    # 2. Define a strict input to save credits
    # Using a specific URL is safer than a broad search
    run_input = {
        # You can pass the Page URL directly instead of the Ad Library URL
        "urls": [
            {"url": "https://www.facebook.com/Zillow"}
        ],
        "max_items": 10
    }

    print("🚀 Starting synchronous Actor run...")

    # .call() is synchronous and will wait until completion
    run = client.actor("curious_coder/facebook-ads-library-scraper").call(run_input=run_input,max_items=10)
    print(run)
    if run and run.get("status") == "SUCCEEDED":
        print(f"✅ Run Succeeded! Dataset ID: {run['defaultDatasetId']}")

        # Fetch the results
        dataset = client.dataset(run["defaultDatasetId"])
        results = dataset.list_items().items

        print(f"Retrieved {len(results)} items:")
        for ad in results:
            print(f"- Ad ID: {ad.get('adId')} | Copy: {ad.get('adCopy', '')[:50]}...")
    else:
        print(f"Run failed or timed out. Status: {run.get('status') if run else 'No Response'}")


if __name__ == "__main__":
    main()