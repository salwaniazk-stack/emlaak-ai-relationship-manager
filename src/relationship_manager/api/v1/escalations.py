from fastapi import APIRouter

router = APIRouter()


@router.post("/")
def request_escalation() -> dict[str, str]:
    return {"status": "escalation-placeholder"}
