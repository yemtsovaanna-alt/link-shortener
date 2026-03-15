import hashlib
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.redis_client import cache_delete, cache_get, cache_set
from src.links.schemas import LinkCreate, LinkRead, LinkStats, LinkUpdate
from src.links.utils import generate_short_code, is_expired
from src.models.link import Link
from src.models.user import User

REDIRECT_TTL = 300
STATS_TTL = 60
SEARCH_TTL = 60


async def create_link(
    db: AsyncSession,
    redis,
    data: LinkCreate,
    owner: User | None,
) -> Link:
    original_url = str(data.original_url)

    if data.custom_alias:
        result = await db.execute(select(Link).where(Link.short_code == data.custom_alias))
        if result.scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Alias already taken")
        short_code = data.custom_alias
    else:
        for _ in range(5):
            short_code = generate_short_code()
            result = await db.execute(select(Link).where(Link.short_code == short_code))
            if result.scalar_one_or_none() is None:
                break
        else:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate unique short code")

    link = Link(
        short_code=short_code,
        original_url=original_url,
        owner_id=owner.id if owner else None,
        expires_at=data.expires_at,
    )
    db.add(link)
    await db.commit()
    await db.refresh(link)
    return link


async def get_link_by_short_code(db: AsyncSession, short_code: str) -> Link | None:
    result = await db.execute(
        select(Link).where(Link.short_code == short_code, Link.deleted_at.is_(None))
    )
    return result.scalar_one_or_none()


async def redirect_link(db: AsyncSession, redis, short_code: str) -> str:
    cache_key = f"redirect:{short_code}"
    cached = await cache_get(redis, cache_key)
    if cached:
        return cached

    link = await get_link_by_short_code(db, short_code)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link not found")
    if is_expired(link):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Link has expired")

    await cache_set(redis, cache_key, link.original_url, REDIRECT_TTL)
    return link.original_url


async def increment_stats(db: AsyncSession, redis, short_code: str) -> None:
    link = await get_link_by_short_code(db, short_code)
    if link is None:
        return
    link.access_count += 1
    link.last_accessed = datetime.now(timezone.utc)
    await db.commit()
    await cache_delete(redis, f"stats:{short_code}")


async def get_stats(db: AsyncSession, redis, short_code: str) -> LinkStats:
    cache_key = f"stats:{short_code}"
    cached = await cache_get(redis, cache_key)
    if cached and isinstance(cached, dict):
        return LinkStats(**cached)

    link = await get_link_by_short_code(db, short_code)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link not found")

    stats = LinkStats.model_validate(link)
    await cache_set(redis, cache_key, stats.model_dump(mode="json"), STATS_TTL)
    return stats


async def update_link(
    db: AsyncSession,
    redis,
    short_code: str,
    data: LinkUpdate,
    current_user: User,
) -> Link:
    link = await get_link_by_short_code(db, short_code)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link not found")
    if link.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    link.original_url = str(data.original_url)
    if data.expires_at is not None:
        link.expires_at = data.expires_at
    await db.commit()
    await db.refresh(link)
    await cache_delete(redis, f"redirect:{short_code}", f"stats:{short_code}")
    return link


async def delete_link(
    db: AsyncSession,
    redis,
    short_code: str,
    current_user: User,
) -> None:
    link = await get_link_by_short_code(db, short_code)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link not found")
    if link.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    link.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    await cache_delete(redis, f"redirect:{short_code}", f"stats:{short_code}")


async def search_links(db: AsyncSession, redis, original_url: str) -> list[Link]:
    url_hash = hashlib.sha256(original_url.encode()).hexdigest()[:16]
    cache_key = f"search:{url_hash}"
    cached = await cache_get(redis, cache_key)
    if cached and isinstance(cached, list):
        return [LinkRead(**item) for item in cached]

    result = await db.execute(
        select(Link).where(
            Link.original_url == original_url,
            Link.deleted_at.is_(None),
        )
    )
    links = list(result.scalars().all())
    serialized = [LinkRead.model_validate(lnk).model_dump(mode="json") for lnk in links]
    await cache_set(redis, cache_key, serialized, SEARCH_TTL)
    return links


async def cleanup_links(db: AsyncSession, redis, days: int, current_user: User) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(
        select(Link).where(
            Link.owner_id == current_user.id,
            Link.deleted_at.is_(None),
            Link.last_accessed < cutoff,
        )
    )
    links = list(result.scalars().all())

    now = datetime.now(timezone.utc)
    for link in links:
        link.deleted_at = now
        await cache_delete(redis, f"redirect:{link.short_code}", f"stats:{link.short_code}")

    await db.commit()
    return len(links)


async def get_expired_links(
    db: AsyncSession, skip: int = 0, limit: int = 20
) -> list[Link]:
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(Link)
        .where(Link.expires_at <= now, Link.deleted_at.is_(None))
        .offset(skip)
        .limit(limit)
    )
    return list(result.scalars().all())
