from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.user import User


class Transaction(Base):
    __tablename__ = "transactions"

    transaction_id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    category_id: Mapped[int] = mapped_column(Integer, nullable=False)
    transaction_type: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('income', 'expense')",
            name="transaction_type_valid",
        ),
        CheckConstraint("amount > 0", name="amount_positive"),
        ForeignKeyConstraint(
            ["user_id", "category_id", "transaction_type"],
            [
                "categories.user_id",
                "categories.category_id",
                "categories.category_type",
            ],
            ondelete="NO ACTION",
            onupdate="NO ACTION",
        ),
        Index(
            "idx_transactions_user_date_id",
            "user_id",
            transaction_date.desc(),
            transaction_id.desc(),
        ),
        Index(
            "idx_transactions_user_cat_date",
            "user_id",
            "category_id",
            "transaction_date",
        ),
    )

    user: Mapped[User] = relationship(
        back_populates="transactions",
        overlaps="category,transactions",
    )
    category: Mapped[Category] = relationship(
        back_populates="transactions",
        overlaps="transactions,user",
    )
