from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, get_current_user


router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
def me(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return {"tenant_id": user.tenant_id}

