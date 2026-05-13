from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from datetime import datetime, timedelta
from typing import Optional
from dotenv import load_dotenv
import os

from database import get_db
from models import User, Profile, Subscription, SubPlan, SubStatus

load_dotenv()

SECRET_KEY                  = os.getenv("SECRET_KEY")
ALGORITHM                   = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60))

router      = APIRouter(prefix="/auth", tags=["Auth"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
http_bearer = HTTPBearer()


# --- Schemas ||||||||||||||-------------

class RegisterData(BaseModel):
    email:    str
    password: str

class LoginData(BaseModel):
    email:    str
    password: str

class ProfileCreate(BaseModel):
    name:      str
    is_kids:   Optional[bool] = False

class ProfileUpdate(BaseModel):
    name:      Optional[str]  = None
    is_kids:   Optional[bool] = None
    avatar_url:Optional[str]  = None


# --- Plan hierarchy ||||||||||||||------
# Used to check if a user's plan is sufficient to access content.

PLAN_RANK = {
    SubPlan.free:     0,
    SubPlan.basic:    1,
    SubPlan.standard: 2,
    SubPlan.premium:  3,
}

def can_access(user_plan: SubPlan, required_plan: SubPlan) -> bool:
    return PLAN_RANK.get(user_plan, 0) >= PLAN_RANK.get(required_plan, 0)


# --- Helpers ||||||||||||||-------------

def hash_password(p: str) -> str:
    return pwd_context.hash(p)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire    = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(http_bearer),
    db: Session = Depends(get_db)
) -> User:
    err = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token"
    )
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise err
    except JWTError:
        raise err

    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise err
    return user

def get_admin_user(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user

def get_user_plan(user: User) -> SubPlan:
    if not user.subscription:
        return SubPlan.free
    if user.subscription.status != SubStatus.active:
        return SubPlan.free
    return user.subscription.plan

def serialize_profile(profile: Profile) -> dict:
    return {
        "id":         profile.id,
        "name":       profile.name,
        "avatar_url": profile.avatar_url,
        "is_kids":    profile.is_kids,
    }

def serialize_user(user: User) -> dict:
    plan = get_user_plan(user)
    return {
        "id":       user.id,
        "email":    user.email,
        "is_admin": user.is_admin,
        "plan":     plan,
        "profiles": [serialize_profile(p) for p in user.profiles],
        "subscription": {
            "plan":       user.subscription.plan       if user.subscription else SubPlan.free,
            "status":     user.subscription.status     if user.subscription else SubStatus.active,
            "expires_at": user.subscription.expires_at.isoformat()
                          if user.subscription and user.subscription.expires_at else None,
        } if user.subscription else {"plan": SubPlan.free, "status": SubStatus.active, "expires_at": None},
    }


# --- Routes ||||||||||||||--------------

@router.post("/register", status_code=201)
def register(data: RegisterData, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == data.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email           = data.email.strip().lower(),
        hashed_password = hash_password(data.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Auto-create a free subscription
    db.add(Subscription(user_id=user.id, plan=SubPlan.free, status=SubStatus.active))

    # Auto-create a default profile
    db.add(Profile(user_id=user.id, name="Profile 1"))

    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": str(user.id)})
    return {
        "access_token": token,
        "token_type":   "bearer",
        "user":         serialize_user(user)
    }


@router.post("/login")
def login(data: LoginData, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email.lower()).first()
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token({"sub": str(user.id)})
    return {
        "access_token": token,
        "token_type":   "bearer",
        "user":         serialize_user(user)
    }


@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    return serialize_user(current_user)


# --- Profile management ||||||||||||||--

@router.get("/profiles")
def get_profiles(current_user: User = Depends(get_current_user)):
    return [serialize_profile(p) for p in current_user.profiles]


@router.post("/profiles", status_code=201)
def create_profile(
    data:         ProfileCreate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    if len(current_user.profiles) >= 5:
        raise HTTPException(status_code=400, detail="Maximum 5 profiles per account")

    profile = Profile(
        user_id  = current_user.id,
        name     = data.name.strip(),
        is_kids  = data.is_kids,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return serialize_profile(profile)


@router.patch("/profiles/{profile_id}")
def update_profile(
    profile_id:   int,
    data:         ProfileUpdate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    profile = db.query(Profile).filter(
        Profile.id      == profile_id,
        Profile.user_id == current_user.id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    if data.name       is not None: profile.name       = data.name.strip()
    if data.is_kids    is not None: profile.is_kids    = data.is_kids
    if data.avatar_url is not None: profile.avatar_url = data.avatar_url

    db.commit()
    db.refresh(profile)
    return serialize_profile(profile)


@router.delete("/profiles/{profile_id}", status_code=204)
def delete_profile(
    profile_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    if len(current_user.profiles) <= 1:
        raise HTTPException(status_code=400, detail="Cannot delete your last profile")

    profile = db.query(Profile).filter(
        Profile.id      == profile_id,
        Profile.user_id == current_user.id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    db.delete(profile)
    db.commit()