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
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.user import User


class Budget(Base):
    __tablename__ = "budgets"

    budget_id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    category_id: Mapped[int] = mapped_column(Integer, nullable=False)
    category_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="expense",
        server_default=text("'expense'"),
    )
    monthly_limit: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "category_type = 'expense'",
            name="category_type_expense",
        ),
        CheckConstraint("monthly_limit > 0", name="monthly_limit_positive"),
        CheckConstraint(
            "EXTRACT(DAY FROM period_start) = 1",
            name="period_start_first_day",
        ),
        ForeignKeyConstraint(
            ["user_id", "category_id", "category_type"],
            [
                "categories.user_id",
                "categories.category_id",
                "categories.category_type",
            ],
            ondelete="CASCADE",
            onupdate="NO ACTION",
        ),
        UniqueConstraint(
            "user_id",
            "period_start",
            "category_id",
            name="uq_budgets_user_id_period_start_category_id",
        ),
    )

    user: Mapped[User] = relationship(
        back_populates="budgets",
        overlaps="budgets,category",
    )
    category: Mapped[Category] = relationship(
        back_populates="budgets",
        overlaps="budgets,user",
    )
