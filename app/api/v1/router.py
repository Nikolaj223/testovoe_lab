from fastapi import APIRouter

from app.api.v1 import admin, contact, health, metrics


api_router = APIRouter()
api_router.include_router(contact.router)
api_router.include_router(health.router)
api_router.include_router(metrics.router)
api_router.include_router(admin.router)

