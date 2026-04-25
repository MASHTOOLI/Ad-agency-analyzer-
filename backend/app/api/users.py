import jwt
from app.core.config import settings
from app.core.database import get_db
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from app.schemas.pydanticschema import UserCreate, UserPrivate ,Token
from app.services.auth import hash_password, verify_password, create_access_token, oauth2_scheme
from app.models.User import User
from sqlalchemy.sql.coercions import expect

router = APIRouter(
    prefix="/users",
    tags=["users"]
)

@router.post("/register", response_model=UserPrivate,status_code=status.HTTP_201_CREATED)
def register_user(user:UserCreate,db = Depends(get_db)):
    hash_pwd = hash_password(user.password)
    new_user = User(
        email=user.email.lower(),
        username=user.username,
        password=hash_pwd,
        agency_id=user.agency_id,  # Extracting agency_id from the Pydantic schema
        role=user.role  # Extracting role from the Pydantic schema
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@router.post("/login",response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username.lower()).first()

    if not user or not verify_password(form_data.password, user.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Incorrect email or password",
                            headers={"WWW-Authenticate": "Bearer"})

    access_token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me",response_model=UserPrivate)
def get_current_user(token: str = Depends(oauth2_scheme), db = Depends(get_db)):
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY.get_secret_value(),
            algorithms=[settings.ALGORITHM]
        )
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401,detail="Invalid token")
        user = db.query(User).filter(User.id == int(user_id)).first()
        if user is None:
            raise HTTPException(status_code=401,detail="User not found")
        return user
    except jwt.PyJWTError:
        raise HTTPException(status_code=401,detail="could not validate credentials")