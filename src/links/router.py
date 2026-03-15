from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.redis_client import get_redis
from src.database.session import get_db
from src.dependencies import get_current_user, get_optional_user
from src.links import service
from src.links.schemas import LinkCreate, LinkRead, LinkStats, LinkUpdate
from src.models.user import User

router = APIRouter(prefix="/links", tags=["links"])


# 1 — static before parametric
@router.get("/search", response_model=list[LinkRead])
async def search(
    original_url: str = Query(...),
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
):
    return await service.search_links(db, redis, original_url)


# 2
@router.delete("/cleanup", status_code=status.HTTP_200_OK)
async def cleanup(
    days: int = Query(30, ge=1),
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    count = await service.cleanup_links(db, redis, days, current_user)
    return {"deleted": count}


# 3
@router.get("/expired", response_model=list[LinkRead])
async def expired_links(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    return await service.get_expired_links(db, skip=skip, limit=limit)


# 4
@router.post("/shorten", response_model=LinkRead, status_code=status.HTTP_201_CREATED)
async def shorten(
    data: LinkCreate,
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
    owner: User | None = Depends(get_optional_user),
):
    return await service.create_link(db, redis, data, owner)


# 5
@router.get("/{short_code}/stats", response_model=LinkStats)
async def stats(
    short_code: str,
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
):
    return await service.get_stats(db, redis, short_code)


# 6
@router.get("/{short_code}", response_class=RedirectResponse)
async def redirect(
    short_code: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
):
    url = await service.redirect_link(db, redis, short_code)
    background_tasks.add_task(service.increment_stats, db, redis, short_code)
    return RedirectResponse(url=url, status_code=status.HTTP_302_FOUND)


# 7
@router.delete("/{short_code}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(
    short_code: str,
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    await service.delete_link(db, redis, short_code, current_user)


# 8
@router.put("/{short_code}", response_model=LinkRead)
async def update(
    short_code: str,
    data: LinkUpdate,
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    return await service.update_link(db, redis, short_code, data, current_user)
