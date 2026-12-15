from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.budget import Budget
    from app.models.transaction import Transaction
    from app.models.user import User


class Category(Base):
    __tablename__ = "categories"

    category_id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category_type: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "category_type IN ('income', 'expense')",
            name="category_type_valid",
        ),
        UniqueConstraint(
            "user_id",
            "category_id",
            "category_type",
            name="uq_categories_user_id_category_id_category_type",
        ),
        Index(
            "uq_categories_user_id_lower_name_category_type",
            "user_id",
            func.lower(name),
            "category_type",
            unique=True,
        ),
    )

    user: Mapped[User] = relationship(back_populates="categories")
    transactions: Mapped[list[Transaction]] = relationship(
        back_populates="category",
        passive_deletes="all",
        overlaps="transactions,user",
    )
    budgets: Mapped[list[Budget]] = relationship(
        back_populates="category",
        passive_deletes=True,
        overlaps="budgets,user",
    )
