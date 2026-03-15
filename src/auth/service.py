from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.schemas import UserCreate
from src.auth.utils import hash_password, verify_password
from src.models.user import User


async def register_user(db: AsyncSession, data: UserCreate) -> User:
    result = await db.execute(
        select(User).where((User.username == data.username) | (User.email == data.email))
    )
    existing = result.scalar_one_or_none()
    if existing:
        raise ValueError("Username or email already registered")

    user = User(
        username=data.username,
        email=data.email,
        hashed_password=hash_password(data.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, username: str, password: str) -> User | None:
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(password, user.hashed_password):
        return None
    return user
