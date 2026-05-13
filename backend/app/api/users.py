import uuid as _uuid

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user, get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.User import User
from app.schemas.pydanticschema import (
    Token,
    UserCreate,
    UserInvite,
    UserMemberResponse,
    UserPrivate,
    UserRoleUpdate,
)
from app.services.auth import (
    create_access_token,
    hash_password,
    oauth2_scheme,
    verify_password,
)

router = APIRouter(prefix="/users", tags=["users"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_agency_member(db: Session, user_id: _uuid.UUID, admin: User) -> User:
    """Fetch a user who belongs to the same agency as *admin*, or 404."""
    member = (
        db.query(User)
        .filter(User.id == user_id, User.agency_id == admin.agency_id)
        .first()
    )
    if not member:
        raise HTTPException(status_code=404, detail="User not found in your agency")
    return member


def _is_sole_admin(db: Session, agency_id, exclude_user_id=None) -> bool:
    """Return True if the agency would have zero admins after removing exclude_user_id."""
    q = db.query(User).filter(User.agency_id == agency_id, User.role == "admin")
    if exclude_user_id:
        q = q.filter(User.id != exclude_user_id)
    return q.count() == 0


def _enrich(user: User, db: Session) -> dict:
    """Build a UserMemberResponse-compatible dict, marking the sole/last admin as owner."""
    is_owner = (user.role == "admin") and _is_sole_admin(db, user.agency_id, exclude_user_id=user.id)
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "is_agency_owner": is_owner,
    }


# ---------------------------------------------------------------------------
# Existing endpoints
# ---------------------------------------------------------------------------

@router.post("/register", response_model=UserPrivate, status_code=status.HTTP_201_CREATED)
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    hash_pwd = hash_password(user.password)
    new_user = User(
        email=user.email.lower(),
        username=user.username,
        password=hash_pwd,
        agency_id=user.agency_id,
        role=user.role,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@router.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username.lower()).first()
    if not user or not verify_password(form_data.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserPrivate)
def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/agency-invite", response_model=UserPrivate, status_code=status.HTTP_201_CREATED)
def invite_agency_user(
    invite_data: UserInvite,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
):
    if db.query(User).filter(User.email == invite_data.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    if db.query(User).filter(User.username == invite_data.username).first():
        raise HTTPException(status_code=400, detail="Username already taken")

    hash_pwd = hash_password(invite_data.password)
    new_user = User(
        email=invite_data.email.lower(),
        username=invite_data.username,
        password=hash_pwd,
        agency_id=current_admin.agency_id,
        role=invite_data.role,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


# ---------------------------------------------------------------------------
# New member-management endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/agency-members",
    response_model=list[UserMemberResponse],
    summary="List all users in the admin's agency",
)
def list_agency_members(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
):
    """Returns every user who belongs to the same agency as the calling admin."""
    members = (
        db.query(User)
        .filter(User.agency_id == current_admin.agency_id)
        .all()
    )
    return [_enrich(m, db) for m in members]


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a team member from the agency",
)
def remove_agency_member(
    user_id: _uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
):
    """
    Delete a user from the agency.

    Rules:
    - You cannot remove yourself.
    - You cannot remove the last admin (would lock everyone out).
    """
    member = _get_agency_member(db, user_id, current_admin)

    if member.id == current_admin.id:
        raise HTTPException(status_code=400, detail="You cannot remove yourself.")

    if member.role == "admin" and _is_sole_admin(db, current_admin.agency_id, exclude_user_id=user_id):
        raise HTTPException(
            status_code=400,
            detail="Cannot remove the only admin. Promote another member first.",
        )

    db.delete(member)
    db.commit()


@router.patch(
    "/{user_id}/role",
    response_model=UserMemberResponse,
    summary="Change a team member's role",
)
def update_member_role(
    user_id: _uuid.UUID,
    body: UserRoleUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
):
    """
    Change a user's role to 'admin' or 'member'.

    Rules:
    - Valid roles: 'admin', 'member'.
    - Cannot demote the only admin.
    """
    allowed_roles = {"admin", "member"}
    if body.role not in allowed_roles:
        raise HTTPException(status_code=422, detail=f"Role must be one of {allowed_roles}")

    member = _get_agency_member(db, user_id, current_admin)

    if (
        member.role == "admin"
        and body.role != "admin"
        and _is_sole_admin(db, current_admin.agency_id, exclude_user_id=user_id)
    ):
        raise HTTPException(
            status_code=400,
            detail="Cannot demote the only admin. Promote another member first.",
        )

    member.role = body.role
    db.commit()
    db.refresh(member)
    return _enrich(member, db)