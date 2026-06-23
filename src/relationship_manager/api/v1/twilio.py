from fastapi import APIRouter, Request

router = APIRouter()


@router.post("/voice")
async def inbound_voice_webhook(request: Request) -> dict[str, str]:
    """Entry point for inbound Twilio voice calls."""
    _ = await request.form()
    return {"status": "received"}
