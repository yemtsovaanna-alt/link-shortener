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

## Быстрый старт

```bash
# Запустить сервисы
docker-compose up -d

# Применить миграции
docker-compose exec app alembic upgrade head

# API доступно по адресу http://localhost:8000
# Swagger-документация: http://localhost:8000/docs
```

## Эндпоинты API

### Аутентификация
| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/auth/register` | Регистрация пользователя |
| POST | `/auth/login` | Вход → JWT-токен |

### Ссылки
| Метод | Путь | Авторизация | Описание |
|-------|------|-------------|----------|
| GET | `/links/search?original_url=...` | Нет | Поиск по URL |
| DELETE | `/links/cleanup?days=30` | Да | Мягкое удаление неиспользуемых ссылок |
| GET | `/links/expired` | Нет | История истёкших ссылок |
| POST | `/links/shorten` | Опционально | Создать короткую ссылку |
| GET | `/links/{code}/stats` | Нет | Статистика ссылки |
| GET | `/links/{code}` | Нет | Редирект 302 |
| DELETE | `/links/{code}` | Да | Удалить ссылку |
| PUT | `/links/{code}` | Да | Обновить ссылку |

## Запуск тестов

```bash
# Создать venv на Python 3.13
python3.13 -m venv .venv313
source .venv313/bin/activate
pip install -r requirements.txt

# Запустить тесты с покрытием
pytest --cov=src tests/ --cov-report=html --cov-report=term-missing

# Открыть HTML-отчёт
open htmlcov/index.html
```

## Нагрузочное тестирование

```bash
locust -f tests/load/locustfile.py --host=http://localhost:8000
# Открыть http://localhost:8089 для настройки и запуска теста
```

## Переменные окружения

Скопировать `.env.example` в `.env` и настроить:

```
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/link_shortener
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=ваш-секретный-ключ
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
```

## Стратегия кеширования

| Ключ | Содержимое | TTL |
|------|-----------|-----|
| `redirect:{code}` | оригинальный URL | 300 с |
| `stats:{code}` | JSON со статистикой | 60 с |
| `search:{hash}` | JSON-список ссылок | 60 с |

Статистика переходов обновляется через **BackgroundTasks** уже после отправки ответа клиенту — редирект не блокируется.
