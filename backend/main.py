from fastapi import FastAPI

# Initialize the FastAPI app
app = FastAPI(
    title="TF39 Intelligence API",
    description="Backend engine for competitor analysis and AI strategy generation.",
    version="1.0.0"
)

# A simple root endpoint to verify the server is running
@app.get("/")
async def root():
    return {
        "status": "online",
        "message": "Welcome to the TF39 API. The engine is running.",
        "docs_url": "/docs"
    }

# A health check endpoint (useful later for Docker and deployment)
@app.get("/health")
async def health_check():
    return {"status": "healthy"}