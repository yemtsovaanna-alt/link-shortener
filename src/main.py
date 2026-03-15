from contextlib import asynccontextmanager

from fastapi import FastAPI, status
from fastapi.responses import RedirectResponse

from src.auth.router import router as auth_router
from src.database.redis_client import close_redis_pool, get_redis_pool
from src.links import service as link_service
from src.links.router import router as links_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_redis_pool()
    yield
    await close_redis_pool()


app = FastAPI(title="Link Shortener", version="1.0.0", lifespan=lifespan)

app.include_router(auth_router)
app.include_router(links_router)


@app.get("/{short_code}", include_in_schema=False)
async def root_redirect(short_code: str):
    from fastapi import BackgroundTasks, Depends
    from src.database.session import get_db
    from src.database.redis_client import get_redis
    # Convenience redirect at root level — handled by links router; kept for direct access
    return RedirectResponse(url=f"/links/{short_code}", status_code=status.HTTP_302_FOUND)
