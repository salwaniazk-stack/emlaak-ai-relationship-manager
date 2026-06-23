from fastapi import APIRouter

from relationship_manager.api.v1 import escalations, health, investors, tickets, twilio

router = APIRouter()
router.include_router(health.router, tags=["health"])
router.include_router(twilio.router, prefix="/twilio", tags=["twilio"])
router.include_router(tickets.router, prefix="/tickets", tags=["tickets"])
router.include_router(investors.router, prefix="/investors", tags=["investors"])
router.include_router(escalations.router, prefix="/escalations", tags=["escalations"])
