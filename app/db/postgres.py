from contextlib import asynccontextmanager
from typing import AsyncIterator, Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.config import settings


@asynccontextmanager
async def get_checkpointer() -> AsyncIterator[Any]:
    """Yield an AsyncPostgresSaver when DATABASE_URL is set, else MemorySaver."""
    db_url = (settings.database_url or "").strip()
    if not db_url:
        yield MemorySaver()
        return

    try:
        async with AsyncPostgresSaver.from_conn_string(db_url) as saver:
            await saver.setup()
            yield saver
    except Exception:
        yield MemorySaver()