import psycopg2
import psycopg2.extras
from psycopg2.pool import SimpleConnectionPool
from contextlib import contextmanager
from dotenv import load_dotenv
import os

load_dotenv()

# ВАЖЛИВО: У файлі .env зміни DB_PORT на 6543 (це спеціальний порт Supabase для API)
DB_CONFIG = {
    "host":            os.getenv("DB_HOST"),
    "database":        os.getenv("DB_NAME", "postgres"),
    "user":            os.getenv("DB_USER", "postgres"),
    "password":        os.getenv("DB_PASSWORD"),
    "port":            int(os.getenv("DB_PORT", 6543)), 
    "sslmode":         "require",
    "connect_timeout": 10,
}

# Створюємо пул з'єднань (від 1 до 10 одночасних підключень)
try:
    pool = SimpleConnectionPool(1, 10, **DB_CONFIG)
except Exception as e:
    print(f"Помилка створення пулу БД: {e}")
    pool = None

@contextmanager
def get_db():
    if not pool:
        raise Exception("Database pool not initialized")
    conn = pool.getconn()
    try:
        yield conn
    finally:
        # Повертаємо з'єднання в пул замість того, щоб закривати його
        pool.putconn(conn)

def fetch_one(query: str, params=()) -> dict | None:
    with get_db() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params)
            row = cur.fetchone()
            return dict(row) if row else None

def fetch_all(query: str, params=()) -> list[dict]:
    with get_db() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params)
            return [dict(r) for r in cur.fetchall()]

def execute(query: str, params=(), returning: bool = False):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            conn.commit()
            if returning:
                return cur.fetchone()[0]