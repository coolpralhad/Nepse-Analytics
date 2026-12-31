from fastapi import FastAPI, HTTPException
from sqlalchemy import text

from app.api.analytics import router as analytics_router
from app.db.session import engine


app = FastAPI(
    title="NEPSE Analytics Engine",
    description="Market analytics and swing trading platform",
    version="1.0.0",
)

app.include_router(analytics_router)


@app.get("/")
def root():
    return {
        "message": "NEPSE Analytics Engine API",
        "status": "running",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "application": "NEPSE Analytics Engine",
    }


@app.get("/health/db")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        )
