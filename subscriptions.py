from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime, timedelta, timezone

from database import get_db
from models import User, Subscription, SubPlan, SubStatus
from auth import get_current_user

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


# --- Plan details ||||||||||||||--------

PLANS = {
    SubPlan.free: {
        "name":        "Free",
        "price":       0,
        "price_str":   "Free",
        "quality":     "480p",
        "screens":     1,
        "downloads":   False,
        "description": "Limited content, ads supported",
        "perks": ["Access to free content", "480p quality", "1 screen at a time"],
    },
    SubPlan.basic: {
        "name":        "Basic",
        "price":       9900,      # R99.00 in cents
        "price_str":   "R99/month",
        "quality":     "720p",
        "screens":     1,
        "downloads":   False,
        "description": "All content, HD quality",
        "perks": ["All content unlocked", "720p HD quality", "1 screen at a time", "No ads"],
    },
    SubPlan.standard: {
        "name":        "Standard",
        "price":       14900,
        "price_str":   "R149/month",
        "quality":     "1080p",
        "screens":     2,
        "downloads":   True,
        "description": "Full HD, 2 screens",
        "perks": ["All content unlocked", "1080p Full HD", "2 screens at a time", "Downloads"],
    },
    SubPlan.premium: {
        "name":        "Premium",
        "price":       19900,
        "price_str":   "R199/month",
        "quality":     "4K Ultra HD",
        "screens":     4,
        "downloads":   True,
        "description": "4K Ultra HD, 4 screens",
        "perks": ["All content unlocked", "4K Ultra HD + HDR", "4 screens at a time", "Downloads", "Spatial audio"],
    },
}


def serialize_subscription(sub: Subscription) -> dict:
    plan_info = PLANS.get(sub.plan, {})
    return {
        "plan":        sub.plan,
        "status":      sub.status,
        "started_at":  sub.started_at.isoformat(),
        "expires_at":  sub.expires_at.isoformat() if sub.expires_at else None,
        **plan_info,
    }


# --- Get all plans ||||||||||||||-------

@router.get("/plans")
def get_plans():
    return [
        {"plan": plan, **info}
        for plan, info in PLANS.items()
    ]


# --- Get my subscription ||||||||||||||-

@router.get("/me")
def my_subscription(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    if not current_user.subscription:
        return {"plan": SubPlan.free, "status": SubStatus.active}
    return serialize_subscription(current_user.subscription)


# --- Subscribe / Upgrade / Downgrade ------------
# In a real app this would hit Stripe first.
# Here we simulate a successful payment and activate the plan.

class SubscribeData(BaseModel):
    plan: str


@router.post("/subscribe")
def subscribe(
    data:         SubscribeData,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    valid_plans = [p.value for p in SubPlan]
    if data.plan not in valid_plans:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid plan. Choose from: {valid_plans}"
        )

    plan       = SubPlan(data.plan)
    expires_at = datetime.now(timezone.utc) + timedelta(days=30)

    if current_user.subscription:
        current_user.subscription.plan       = plan
        current_user.subscription.status     = SubStatus.active
        current_user.subscription.expires_at = expires_at
    else:
        db.add(Subscription(
            user_id    = current_user.id,
            plan       = plan,
            status     = SubStatus.active,
            expires_at = expires_at,
        ))

    db.commit()

    plan_info = PLANS.get(plan, {})
    return {
        "message":    f"Subscribed to {plan_info.get('name', plan)} plan",
        "plan":       plan,
        "expires_at": expires_at.isoformat(),
        **plan_info,
    }


# --- Cancel subscription ||||||||||||||-

@router.post("/cancel")
def cancel(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    if not current_user.subscription:
        raise HTTPException(status_code=404, detail="No active subscription")

    current_user.subscription.status = SubStatus.cancelled
    db.commit()
    return {"message": "Subscription cancelled. Access until expiry date."}