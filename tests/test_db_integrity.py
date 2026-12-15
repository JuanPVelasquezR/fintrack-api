from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Budget, Category, Transaction, User


# ---------------------------------------------------------------------------
# 1. Flujo feliz (Happy path)
# ---------------------------------------------------------------------------


def test_happy_path_creates_full_entity_graph(
    db_session: Session,
    sample_user: User,
    make_category,
) -> None:
    """Crea User -> Category -> Transaction + Budget válidos y verifica relaciones y defaults."""
    category = make_category(
        sample_user,
        name="Alimentación",
        category_type="expense",
        description="Supermercado y restaurantes",
    )

    tx = Transaction(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        transaction_type="expense",
        amount=Decimal("125.50"),
        transaction_date=date(2026, 12, 10),
        description="Compra semanal",
    )
    budget = Budget(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        monthly_limit=Decimal("600.00"),
        period_start=date(2026, 12, 1),
    )

    db_session.add_all([tx, budget])
    db_session.flush()
    db_session.refresh(tx)
    db_session.refresh(budget)

    # Defaults generados por PostgreSQL y tipos reales (Decimal / TIMESTAMPTZ)
    assert sample_user.created_at is not None
    assert sample_user.created_at.tzinfo is not None
    assert category.created_at is not None
    assert category.created_at.tzinfo is not None
    assert tx.created_at is not None
    assert tx.created_at.tzinfo is not None
    assert budget.created_at is not None
    assert budget.created_at.tzinfo is not None
    assert budget.category_type == "expense"
    assert isinstance(tx.amount, Decimal)
    assert tx.amount == Decimal("125.50")
    assert isinstance(budget.monthly_limit, Decimal)
    assert budget.monthly_limit == Decimal("600.00")

    # Consistencia de relaciones ORM
    assert tx.user.user_id == sample_user.user_id
    assert tx.category.category_id == category.category_id
    assert budget.user.user_id == sample_user.user_id
    assert budget.category.category_id == category.category_id
    assert len(sample_user.categories) == 1
    assert len(sample_user.transactions) == 1
    assert len(sample_user.budgets) == 1


# ---------------------------------------------------------------------------
# 2. Aislamiento cross-tenant (FKs compuestas)
# ---------------------------------------------------------------------------


def test_transaction_rejects_other_users_category(
    db_session: Session,
    make_user,
    make_category,
) -> None:
    """Un usuario no puede registrar una transacción usando una categoría de otro usuario."""
    user_a = make_user()
    user_b = make_user()
    category_of_b = make_category(user_b, category_type="expense")

    cross_tenant_tx = Transaction(
        user_id=user_a.user_id,
        category_id=category_of_b.category_id,
        transaction_type="expense",
        amount=Decimal("40.00"),
        transaction_date=date(2026, 12, 10),
    )
    db_session.add(cross_tenant_tx)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_budget_rejects_other_users_category(
    db_session: Session,
    make_user,
    make_category,
) -> None:
    """Un usuario no puede crear un presupuesto apuntando a una categoría de otro usuario."""
    user_a = make_user()
    user_b = make_user()
    category_of_b = make_category(user_b, category_type="expense")

    cross_tenant_budget = Budget(
        user_id=user_a.user_id,
        category_id=category_of_b.category_id,
        monthly_limit=Decimal("300.00"),
        period_start=date(2026, 12, 1),
    )
    db_session.add(cross_tenant_budget)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


# ---------------------------------------------------------------------------
# 3. Políticas ON DELETE
# ---------------------------------------------------------------------------


def test_delete_category_with_transactions_is_blocked(
    db_session: Session,
    sample_user: User,
    make_category,
) -> None:
    """ON DELETE NO ACTION: borrar una categoría con transacciones asociadas debe fallar."""
    category = make_category(sample_user, category_type="expense")
    tx = Transaction(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        transaction_type="expense",
        amount=Decimal("25.00"),
        transaction_date=date(2026, 12, 10),
    )
    db_session.add(tx)
    db_session.flush()

    db_session.delete(category)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_delete_category_without_transactions_cascades_budgets(
    db_session: Session,
    sample_user: User,
    make_category,
) -> None:
    """ON DELETE CASCADE: borrar una categoría sin transacciones borra sus presupuestos."""
    category = make_category(sample_user, category_type="expense")
    budget = Budget(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        monthly_limit=Decimal("500.00"),
        period_start=date(2026, 12, 1),
    )
    db_session.add(budget)
    db_session.flush()
    budget_id = budget.budget_id

    db_session.delete(category)
    db_session.flush()
    db_session.expire_all()

    remaining_budget = db_session.scalar(
        select(Budget).where(Budget.budget_id == budget_id)
    )
    assert remaining_budget is None

def test_delete_user_cascades_all_entities(
    db_session: Session,
    sample_user: User,
    make_category,
) -> None:

    category = make_category(
        sample_user,
        name="Alimentación",
        category_type="expense",
        description="Supermercado y restaurantes",
    )

     
    tx = Transaction(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        transaction_type="expense",
        amount=Decimal("125.50"),
        transaction_date=date(2026, 12, 10),
        description="Compra semanal",
    )

    budget = Budget(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        monthly_limit=Decimal("600.00"),
        period_start=date(2026, 12, 1),
    )

    db_session.add_all([tx, budget])
    db_session.flush()

    saved_category_id = category.category_id
    saved_user_id = sample_user.user_id
    saved_transaction_id = tx.transaction_id
    saved_budget_id = budget.budget_id



    db_session.delete(sample_user)
    db_session.flush()
    db_session.expire_all()

    remaining_budget = db_session.scalar(select(Budget).where(Budget.budget_id == saved_budget_id))

    remaining_user = db_session.scalar(select(User).where(User.user_id == saved_user_id))

    remaining_category = db_session.scalar(select(Category).where(Category.category_id == saved_category_id))

    remaining_transaction = db_session.scalar(select(Transaction).where(Transaction.transaction_id == saved_transaction_id))

    assert remaining_transaction is None
    assert remaining_budget is None
    assert remaining_user is None
    assert remaining_category is None
    assert saved_transaction_id is not None
    assert saved_budget_id is not None


# ---------------------------------------------------------------------------
# 4. Restricciones CHECK, UNIQUE, cruce de tipos y ON UPDATE NO ACTION
# ---------------------------------------------------------------------------


def test_user_duplicate_email_is_rejected(
    db_session: Session,
    sample_user: User,
) -> None:
    """UNIQUE (email): no se permiten dos usuarios con el mismo correo."""
    duplicate_user = User(
        email=sample_user.email,
        username="other_user",
        hashed_password="hashed_test_password",
    )
    db_session.add(duplicate_user)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_user_uppercase_email_is_rejected(db_session: Session) -> None:
    """CHECK (email = lower(email)): rechaza correos con mayúsculas."""
    invalid_user = User(
        email="UpperCase@Example.com",
        username="upper_user",
        hashed_password="hashed_test_password",
    )
    db_session.add(invalid_user)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_category_case_insensitive_uniqueness(
    db_session: Session,
    make_user,
    make_category,
) -> None:
    """UNIQUE (user_id, lower(name), category_type): rechaza duplicados case-insensitive
    en el mismo (user_id, category_type), pero permite el mismo nombre en otro tipo o usuario.
    """
    user_a = make_user()
    user_b = make_user()
    make_category(user_a, name="Comida", category_type="expense")
    db_session.commit()

    # Mismo usuario y mismo tipo con distinta capitalización -> rechazado
    duplicate_cat = Category(
        user_id=user_a.user_id,
        name="comida",
        category_type="expense",
    )
    db_session.add(duplicate_cat)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Mismo usuario, distinto category_type -> permitido
    same_name_other_type = make_category(user_a, name="comida", category_type="income")
    assert same_name_other_type.category_id is not None

    # Distinto usuario, mismo category_type -> permitido
    same_name_other_user = make_category(user_b, name="comida", category_type="expense")
    assert same_name_other_user.category_id is not None


@pytest.mark.parametrize("invalid_amount", [Decimal("0.00"), Decimal("-10.00")])
def test_transaction_non_positive_amount_is_rejected(
    db_session: Session,
    sample_user: User,
    make_category,
    invalid_amount: Decimal,
) -> None:
    """CHECK (amount > 0): rechaza transacciones con monto cero o negativo."""
    category = make_category(sample_user, category_type="expense")
    tx = Transaction(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        transaction_type="expense",
        amount=invalid_amount,
        transaction_date=date(2026, 12, 10),
    )
    db_session.add(tx)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.parametrize("invalid_limit", [Decimal("0.00"), Decimal("-100.00")])
def test_budget_non_positive_monthly_limit_is_rejected(
    db_session: Session,
    sample_user: User,
    make_category,
    invalid_limit: Decimal,
) -> None:
    """CHECK (monthly_limit > 0): rechaza presupuestos con límite cero o negativo."""
    category = make_category(sample_user, category_type="expense")
    budget = Budget(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        monthly_limit=invalid_limit,
        period_start=date(2026, 12, 1),
    )
    db_session.add(budget)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_budget_period_start_not_first_day_is_rejected(
    db_session: Session,
    sample_user: User,
    make_category,
) -> None:
    """CHECK (EXTRACT(DAY FROM period_start) = 1): rechaza días distintos al 01."""
    category = make_category(sample_user, category_type="expense")
    budget = Budget(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        monthly_limit=Decimal("400.00"),
        period_start=date(2026, 12, 15),
    )
    db_session.add(budget)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_budget_duplicate_user_period_category_is_rejected(
    db_session: Session,
    sample_user: User,
    make_category,
) -> None:
    """UNIQUE (user_id, period_start, category_id): rechaza presupuesto duplicado."""
    category = make_category(sample_user, category_type="expense")
    first_budget = Budget(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        monthly_limit=Decimal("400.00"),
        period_start=date(2026, 12, 1),
    )
    db_session.add(first_budget)
    db_session.flush()

    duplicate_budget = Budget(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        monthly_limit=Decimal("700.00"),
        period_start=date(2026, 12, 1),
    )
    db_session.add(duplicate_budget)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.parametrize("budget_category_type", ["expense", "income"])
def test_budget_on_income_category_is_rejected(
    db_session: Session,
    sample_user: User,
    make_category,
    budget_category_type: str,
) -> None:
    """Un presupuesto sobre una categoría 'income' es rechazado (por FK compuesta o CHECK)."""
    income_category = make_category(sample_user, name="Salario", category_type="income")
    budget = Budget(
        user_id=sample_user.user_id,
        category_id=income_category.category_id,
        category_type=budget_category_type,
        monthly_limit=Decimal("1000.00"),
        period_start=date(2026, 12, 1),
    )
    db_session.add(budget)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.parametrize(
    ("category_type", "transaction_type"),
    [
        ("expense", "income"),
        ("income", "expense"),
    ],
)
def test_transaction_type_mismatch_with_category_is_rejected(
    db_session: Session,
    sample_user: User,
    make_category,
    category_type: str,
    transaction_type: str,
) -> None:
    """FK compuesta: impide cruzar Transaction 'income' con Category 'expense' (y viceversa)."""
    category = make_category(sample_user, category_type=category_type)
    tx = Transaction(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        transaction_type=transaction_type,
        amount=Decimal("75.00"),
        transaction_date=date(2026, 12, 10),
    )
    db_session.add(tx)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_update_category_type_with_transactions_is_blocked(
    db_session: Session,
    sample_user: User,
    make_category,
) -> None:
    """ON UPDATE NO ACTION: impide cambiar category_type si ya existen transacciones asociadas."""
    category = make_category(sample_user, category_type="expense")
    tx = Transaction(
        user_id=sample_user.user_id,
        category_id=category.category_id,
        transaction_type="expense",
        amount=Decimal("50.00"),
        transaction_date=date(2026, 12, 10),
    )
    db_session.add(tx)
    db_session.flush()

    category.category_type = "income"

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()



