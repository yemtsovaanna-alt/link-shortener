# Link Shortener API

Сервис сокращения ссылок на FastAPI с PostgreSQL, Redis, JWT-аутентификацией и Docker.

## Возможности

- Сокращение URL (анонимно или с авторизацией)
- Пользовательские алиасы
- Срок действия ссылок
- Статистика переходов с кешированием в Redis
- Мягкое удаление и очистка устаревших ссылок
- JWT-аутентификация
- Покрытие тестами 90%+ (unit, functional, load)

## Технологический стек

- **FastAPI 0.115** + uvicorn
- **SQLAlchemy 2.0** async + asyncpg (прод) / aiosqlite (тесты)
- **Redis** через `redis.asyncio`
- **passlib[bcrypt]** + **python-jose** для аутентификации
- **pydantic v2** + pydantic-settings
- **alembic** для миграций
- **pytest** + **pytest-asyncio** + **httpx** + **pytest-cov**
- **locust** для нагрузочного тестирования

---

## Быстрый старт

```bash
# Запустить сервисы
docker compose up -d

# Применить миграции
docker compose exec app alembic upgrade head

# API доступно по адресу http://localhost:8000
# Swagger-документация: http://localhost:8000/docs
```

---

## Описание базы данных

### Таблица `users`
| Колонка | Тип | Описание |
|---------|-----|----------|
| `id` | UUID PK | Идентификатор пользователя |
| `username` | VARCHAR(50), unique | Имя пользователя |
| `email` | VARCHAR(255), unique | Email |
| `hashed_password` | VARCHAR(255) | Хэш пароля (bcrypt) |
| `created_at` | TIMESTAMPTZ | Дата регистрации |
| `is_active` | BOOLEAN | Активен ли аккаунт |

### Таблица `links`
| Колонка | Тип | Описание |
|---------|-----|----------|
| `id` | UUID PK | Идентификатор ссылки |
| `short_code` | VARCHAR(20), unique | Короткий код (8 символов, a-z A-Z 0-9) |
| `original_url` | TEXT | Оригинальный URL |
| `owner_id` | UUID FK → users.id | Владелец (NULL для анонимных) |
| `created_at` | TIMESTAMPTZ | Дата создания |
| `expires_at` | TIMESTAMPTZ, nullable | Срок действия |
| `access_count` | INTEGER | Количество переходов |
| `last_accessed` | TIMESTAMPTZ, nullable | Дата последнего перехода |
| `deleted_at` | TIMESTAMPTZ, nullable | Дата мягкого удаления |

---

## Эндпоинты API

### Аутентификация
| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/auth/register` | Регистрация пользователя |
| POST | `/auth/login` | Вход → JWT-токен |

### Ссылки
| Метод | Путь | Авторизация | Описание |
|-------|------|-------------|----------|
| POST | `/links/shorten` | Опционально | Создать короткую ссылку |
| GET | `/links/{code}` | Нет | Редирект 302 на оригинальный URL |
| DELETE | `/links/{code}` | Да | Удалить ссылку |
| PUT | `/links/{code}` | Да | Обновить оригинальный URL |
| GET | `/links/{code}/stats` | Нет | Статистика ссылки |
| GET | `/links/search?original_url=...` | Нет | Поиск по оригинальному URL |
| DELETE | `/links/cleanup?days=30` | Да | Удалить ссылки, неиспользуемые N дней |
| GET | `/links/expired` | Нет | История истёкших ссылок (с пагинацией) |

---

## Примеры запросов

### Регистрация и вход
```bash
# Регистрация
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "ivan", "email": "ivan@example.com", "password": "secret123"}'

# Вход
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "ivan", "password": "secret123"}'
# → {"access_token": "eyJ...", "token_type": "bearer"}
```

### Создание короткой ссылки
```bash
# Анонимно
curl -X POST http://localhost:8000/links/shorten \
  -H "Content-Type: application/json" \
  -d '{"original_url": "https://example.com/very/long/path"}'

# С авторизацией и кастомным алиасом
curl -X POST http://localhost:8000/links/shorten \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"original_url": "https://example.com", "custom_alias": "mylink", "expires_at": "2026-12-31T23:59:00Z"}'
```

### Использование ссылки
```bash
# Редирект (302)
curl -L http://localhost:8000/links/mylink

# Статистика
curl http://localhost:8000/links/mylink/stats
# → {"short_code": "mylink", "original_url": "...", "access_count": 5, "created_at": "...", "last_accessed": "..."}

# Поиск по оригинальному URL
curl "http://localhost:8000/links/search?original_url=https://example.com"
```

### Управление ссылками (требует авторизации)
```bash
# Обновить URL
curl -X PUT http://localhost:8000/links/mylink \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"original_url": "https://new-url.com"}'

# Удалить ссылку
curl -X DELETE http://localhost:8000/links/mylink \
  -H "Authorization: Bearer <token>"

# Очистить ссылки, не используемые 30+ дней
curl -X DELETE "http://localhost:8000/links/cleanup?days=30" \
  -H "Authorization: Bearer <token>"

# История истёкших ссылок
curl "http://localhost:8000/links/expired?skip=0&limit=20"
```

---

## Запуск тестов

```bash
# Создать venv на Python 3.13
python3.13 -m venv .venv313
source .venv313/bin/activate
pip install -r requirements.txt

# Запустить тесты с покрытием
pytest --cov=src tests/ --cov-report=html --cov-report=term-missing
```

Отчёт о покрытии сохраняется в папку `htmlcov/`. Открыть:
```bash
open htmlcov/index.html
```

Текущее покрытие: **90%** (80 тестов: 11 unit, 64 functional, 5 load-валидации).

### Структура тестов
```
tests/
├── conftest.py              # Фикстуры: SQLite in-memory, mock Redis, test client
├── unit/
│   ├── test_short_code.py   # Генерация коротких кодов
│   └── test_expiration.py   # Логика истечения ссылок
├── functional/
│   ├── test_auth.py         # Регистрация, вход
│   ├── test_links_crud.py   # CRUD операции
│   ├── test_redirect.py     # Редирект, кэш
│   ├── test_stats.py        # Статистика
│   ├── test_search.py       # Поиск
│   ├── test_cleanup.py      # Очистка и история
│   └── test_service_coverage.py  # Покрытие edge-cases
└── load/
    └── locustfile.py        # Нагрузочные сценарии
```

---

## Нагрузочное тестирование

```bash
locust -f tests/load/locustfile.py --host=http://localhost:8000
# Открыть http://localhost:8089 для настройки и запуска теста
```

Сценарии:
- **AnonymousUser (80%)** — создание ссылок + редиректы
- **AuthenticatedUser (15%)** — регистрация, создание, обновление, удаление
- **StatsUser (5%)** — статистика и поиск

Результаты прогона (20 пользователей, 30 сек): **383 запроса, 0 ошибок, медиана 14 мс**.

---

## Переменные окружения

Скопировать `.env.example` в `.env` и настроить:

```
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/link_shortener
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=ваш-секретный-ключ
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
```

---

## Стратегия кеширования

| Ключ | Содержимое | TTL | Инвалидируется при |
|------|-----------|-----|--------------------|
| `redirect:{code}` | оригинальный URL | 300 с | PUT, DELETE |
| `stats:{code}` | JSON со статистикой | 60 с | PUT, DELETE, после перехода |
| `search:{hash}` | JSON-список ссылок | 60 с | — (допустимо устаревание) |

Статистика переходов обновляется через **BackgroundTasks** уже после отправки ответа клиенту — редирект не блокируется.
