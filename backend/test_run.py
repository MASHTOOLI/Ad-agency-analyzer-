import os
from pathlib import Path
from dotenv import load_dotenv

# This finds the directory where your script is actually saved
env_path = Path(__file__).resolve().parent / ".env"

# Load with the explicit path and check if it actually worked
if load_dotenv(dotenv_path=env_path):
    print("Successfully loaded .env file")
else:
    print(f"Failed to load .env. Looked in: {env_path}")

print(f"API Key: {os.getenv('GEMINI_API_KEY')}")