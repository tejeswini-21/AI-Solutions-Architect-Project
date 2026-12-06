from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import MODEL_NAME, MODEL_VERSION, ORGANIZATION_LOCATION, ORGANIZATION_NAME
from app.database import init_db
from app.routers.audit_api import router as audit_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Responsible AI Audit Platform — Renewable Energy Consumption Prediction",
    description=f"Independent Responsible AI Audit API for {ORGANIZATION_NAME} ({ORGANIZATION_LOCATION})",
    version=MODEL_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(audit_router)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "organization": ORGANIZATION_NAME,
        "location": ORGANIZATION_LOCATION,
        "model": f"{MODEL_NAME} v{MODEL_VERSION}",
    }
