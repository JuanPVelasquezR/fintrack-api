from collections.abc import Callable, Generator
from itertools import count

import pytest
from sqlalchemy.orm import Session

from app.core.database import engine
from app.models import Category, User


@pytest.fixture(scope="function")
def db_session() -> Generator[Session, None, None]:
    """Provide an isolated SQLAlchemy 2.0 Session wrapped in a rolled-back transaction.

    Uses `join_transaction_mode="create_savepoint"` so tests can freely call
    `commit()` and `rollback()` (e.g. when asserting `IntegrityError`) without
    persisting changes to PostgreSQL.
    """
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        autoflush=False,
        join_transaction_mode="create_savepoint",
    )

    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


@pytest.fixture(scope="function")
def make_user(db_session: Session) -> Callable[..., User]:
    """Factory fixture to create and flush valid User instances without email collisions."""
    counter = count(1)

    def _make_user(
        *,
        email: str | None = None,
        username: str | None = None,
        hashed_password: str = "hashed_test_password",
    ) -> User:
        idx = next(counter)
        user = User(
            email=email if email is not None else f"user{idx}@example.com",
            username=username if username is not None else f"user_{idx}",
            hashed_password=hashed_password,
        )
        db_session.add(user)
        db_session.flush()
        return user

    return _make_user


@pytest.fixture(scope="function")
def sample_user(make_user: Callable[..., User]) -> User:
    """Default valid User for single-user integrity tests."""
    return make_user(email="test@example.com", username="testuser")


@pytest.fixture(scope="function")
def make_category(db_session: Session) -> Callable[..., Category]:
    """Factory fixture to create and flush valid Category instances for a given User."""
    counter = count(1)

    def _make_category(
        user: User,
        *,
        name: str | None = None,
        category_type: str = "expense",
        description: str | None = None,
    ) -> Category:
        idx = next(counter)
        category = Category(
            user_id=user.user_id,
            name=name if name is not None else f"Category {idx}",
            category_type=category_type,
            description=description,
        )
        db_session.add(category)
        db_session.flush()
        return category

    return _make_category
