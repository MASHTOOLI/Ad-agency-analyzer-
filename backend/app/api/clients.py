import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.Client import Client
from app.models.User import User
from app.models.user_client_access import UserClientAccess
from app.schemas.pydanticschema import ClientCreate, ClientResponse, UserClientAccessCreate
from app.api.deps import get_current_user, get_current_admin_user

router = APIRouter(
    prefix="/clients",
    tags=["clients"]
)


# ---------------------------------------------------------------------------
# Client CRUD
# ---------------------------------------------------------------------------

@router.post("/", response_model=ClientResponse, status_code=status.HTTP_201_CREATED)
def create_client(
    client: ClientCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.agency_id != client.agency_id:
        raise HTTPException(status_code=403, detail="Not authorized to add clients to this agency")

    new_client = Client(
        name=client.name,
        industry=client.industry,
        agency_id=client.agency_id,
    )
    db.add(new_client)
    db.commit()
    db.refresh(new_client)
    return new_client


@router.get("/", response_model=list[ClientResponse])
def list_clients(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    clients = (
        db.query(Client)
        .filter(Client.agency_id == current_user.agency_id)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return clients


@router.get("/{client_id}", response_model=ClientResponse)
def get_client(
    client_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    client = (
        db.query(Client)
        .filter(Client.id == client_id, Client.agency_id == current_user.agency_id)
        .first()
    )
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    return client


# ---------------------------------------------------------------------------
# Client access management (admin only)
# ---------------------------------------------------------------------------

def _get_client_for_admin(db: Session, client_id: uuid.UUID, admin: User) -> Client:
    """Fetch a client that belongs to the admin's agency, or raise 404."""
    client = (
        db.query(Client)
        .filter(Client.id == client_id, Client.agency_id == admin.agency_id)
        .first()
    )
    if not client:
        raise HTTPException(status_code=404, detail="Client not found in your agency")
    return client


def _get_member_in_agency(db: Session, user_id: uuid.UUID, admin: User) -> User:
    """Fetch a user who belongs to the same agency as the admin, or raise 404."""
    member = (
        db.query(User)
        .filter(User.id == user_id, User.agency_id == admin.agency_id)
        .first()
    )
    if not member:
        raise HTTPException(status_code=404, detail="User not found in your agency")
    return member


@router.post(
    "/{client_id}/access",
    status_code=status.HTTP_201_CREATED,
    summary="Grant a member access to a client",
)
def grant_client_access(
    client_id: uuid.UUID,
    body: UserClientAccessCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
):
    """
    Grant a team member access to a specific client.

    - Only admins can call this endpoint.
    - Both the client and the user must belong to the admin's agency.
    - Granting access to a member who already has it is a no-op (idempotent).
    """
    _get_client_for_admin(db, client_id, current_admin)
    _get_member_in_agency(db, body.user_id, current_admin)

    # Idempotent — don't create a duplicate row
    existing = (
        db.query(UserClientAccess)
        .filter(
            UserClientAccess.user_id == body.user_id,
            UserClientAccess.client_id == client_id,
        )
        .first()
    )
    if existing:
        return {"detail": "Access already granted"}

    access = UserClientAccess(user_id=body.user_id, client_id=client_id)
    db.add(access)
    db.commit()
    return {"detail": "Access granted"}


@router.delete(
    "/{client_id}/access/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke a member's access to a client",
)
def revoke_client_access(
    client_id: uuid.UUID,
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
):
    """
    Revoke a team member's access to a specific client.

    - Only admins can call this endpoint.
    - Both the client and the user must belong to the admin's agency.
    """
    _get_client_for_admin(db, client_id, current_admin)
    _get_member_in_agency(db, user_id, current_admin)

    access = (
        db.query(UserClientAccess)
        .filter(
            UserClientAccess.user_id == user_id,
            UserClientAccess.client_id == client_id,
        )
        .first()
    )
    if not access:
        raise HTTPException(status_code=404, detail="No access record found for this user and client")

    db.delete(access)
    db.commit()
