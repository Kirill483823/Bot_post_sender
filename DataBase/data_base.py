from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

engine = create_async_engine("sqlite+aiosqlite:///database.db", echo=True)

SessionLocal = async_sessionmaker(bind = engine, class_ = AsyncSession, expire_on_commit=False)

class Base(DeclarativeBase):
    pass
