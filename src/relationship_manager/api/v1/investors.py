from fastapi import APIRouter

router = APIRouter()


@router.get("/{investor_id}")
def get_investor(investor_id: int) -> dict[str, int]:
    return {"investor_id": investor_id}
