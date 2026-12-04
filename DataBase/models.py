from DataBase.data_base import Base

from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import DateTime, ForeignKey, String, BigInteger, JSON, Text

from datetime import datetime

class Admins(Base):
    __tablename__ = "admins"

    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(32))

    posts: Mapped[list["Post"]] = relationship(back_populates="author")



class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey(
        "admins.telegram_id")
    )
    text: Mapped[str] = mapped_column(String(4096))
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    author: Mapped["Admins"] = relationship(back_populates="posts")


class ScheduledPost(Base):
    __tablename__ = "scheduled_posts"

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("admins.telegram_id"))
    text: Mapped[str] = mapped_column(String(4096))
    media_items: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
