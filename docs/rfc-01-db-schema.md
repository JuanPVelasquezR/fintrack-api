# Mini-RFC #1: Schema de Base de Datos — FinTrack API

## Decisiones de arquitectura
- **Motor:** PostgreSQL.
- **Claves primarias:** `INTEGER` autoincremental (`IDENTITY`) por simplicidad del alcance actual.
- **Dinero:** `NUMERIC(12, 2)` (hasta `9.999.999.999,99`, evitando errores de punto flotante `float`).
- **Fechas y auditoría:** `TIMESTAMPTZ` para `created_at` (evita ambigüedad de zonas horarias servidor/cliente) y `DATE` para fechas de negocio (`transaction_date` manual, `period_start` normalizado al día `01`).
- **Tipos de movimiento:** `TEXT` / `VARCHAR` validado con `CHECK` (en lugar de `BOOLEAN` o `ENUM` nativo) para extensibilidad futura y migraciones más limpias con Alembic.
- **Aislamiento multi-tenant y consistencia de tipo en BD:** FKs compuestas hacia `categories(user_id, category_id, category_type)` para impedir en base de datos referencias cross-user o cruces entre ingresos y gastos.
- **Políticas de borrado:**
  - Eliminar un usuario borra en cascada todas sus entidades (`ON DELETE CASCADE`).
  - Eliminar una categoría con transacciones asociadas se bloquea (`ON DELETE NO ACTION`, permitiendo que `DELETE FROM users` funcione sin conflicto de cascada).
  - Eliminar una categoría sin transacciones borra en cascada sus presupuestos (`ON DELETE CASCADE`).

---

## Tablas

### 1. `users`
| Columna | Tipo | Restricciones |
|---|---|---|
| `user_id` | `INTEGER` | `PRIMARY KEY` |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE`, `CHECK (email = lower(email))` |
| `username` | `VARCHAR(100)` | `NULL` (opcional; el login es por `email`) |
| `hashed_password` | `VARCHAR(255)` | `NOT NULL` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

### 2. `categories`
| Columna | Tipo | Restricciones |
|---|---|---|
| `category_id` | `INTEGER` | `PRIMARY KEY` |
| `user_id` | `INTEGER` | `NOT NULL`, `FK -> users(user_id) ON DELETE CASCADE` |
| `name` | `VARCHAR(100)` | `NOT NULL` |
| `description` | `TEXT` | `NULL` |
| `category_type` | `VARCHAR(20)` | `NOT NULL`, `CHECK (category_type IN ('income', 'expense'))` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

**Constraints e índices adicionales:**
- `UNIQUE (user_id, category_id, category_type)` — objetivo para las FKs compuestas de `transactions` y `budgets`.
- Índice único funcional `UNIQUE (user_id, lower(name), category_type)` — evita duplicados case-insensitive por usuario y tipo sin forzar a mostrar el nombre en minúsculas en el UI.

### 3. `transactions`
| Columna | Tipo | Restricciones |
|---|---|---|
| `transaction_id` | `INTEGER` | `PRIMARY KEY` |
| `user_id` | `INTEGER` | `NOT NULL`, `FK -> users(user_id) ON DELETE CASCADE` |
| `category_id` | `INTEGER` | `NOT NULL` |
| `transaction_type` | `VARCHAR(20)` | `NOT NULL`, `CHECK (transaction_type IN ('income', 'expense'))` |
| `amount` | `NUMERIC(12, 2)` | `NOT NULL`, `CHECK (amount > 0)` |
| `transaction_date` | `DATE` | `NOT NULL` (fecha real del movimiento, elegida por el usuario) |
| `description` | `TEXT` | `NULL` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

**Foreign Keys compuestas e índices:**
- `FK (user_id, category_id, transaction_type) REFERENCES categories(user_id, category_id, category_type) ON DELETE NO ACTION`
- `idx_transactions_user_date_id` en `(user_id, transaction_date DESC, transaction_id DESC)` — listado general paginado por fecha con desempate determinístico.
- `idx_transactions_user_cat_date` en `(user_id, category_id, transaction_date)` — filtro por categoría y agregaciones para presupuestos.

### 4. `budgets`
| Columna | Tipo | Restricciones |
|---|---|---|
| `budget_id` | `INTEGER` | `PRIMARY KEY` |
| `user_id` | `INTEGER` | `NOT NULL`, `FK -> users(user_id) ON DELETE CASCADE` |
| `category_id` | `INTEGER` | `NOT NULL` |
| `category_type` | `VARCHAR(20)` | `NOT NULL DEFAULT 'expense'`, `CHECK (category_type = 'expense')` |
| `monthly_limit` | `NUMERIC(12, 2)` | `NOT NULL`, `CHECK (monthly_limit > 0)` |
| `period_start` | `DATE` | `NOT NULL`, `CHECK (EXTRACT(DAY FROM period_start) = 1)` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

**Foreign Keys compuestas y unicidad:**
- `FK (user_id, category_id, category_type) REFERENCES categories(user_id, category_id, category_type) ON DELETE CASCADE`
- `UNIQUE (user_id, period_start, category_id)` — garantiza un presupuesto por usuario/mes/categoría y su prefijo `(user_id, period_start)` acelera el resumen mensual.

## Edge cases cubiertos
1. **Cambio de `category_type` con transacciones/presupuestos existentes:** bloqueado automáticamente por la FK compuesta (`ON UPDATE NO ACTION`); editar `name` o `description` sigue permitido.
2. **Transacciones sin presupuesto / presupuestos sin transacciones:** los presupuestos son opcionales y no bloquean el registro de movimientos; los resúmenes cruzarán ambos lados sin asumir que exista presupuesto para cada categoría.
3. **Fecha real vs. fecha de registro:** `transaction_date` (`DATE`) la define el usuario; `created_at` (`TIMESTAMPTZ`) la registra automáticamente la BD.