import asyncpg
import os

pool: asyncpg.Pool = None

async def init():
    global pool
    pool = await asyncpg.create_pool(os.getenv("DATABASE_URL"), ssl="require")
    await _create_tables()

async def _create_tables():
    async with pool.acquire() as conn:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS warn_categories (
                id        SERIAL PRIMARY KEY,
                guild_id  BIGINT NOT NULL,
                name      VARCHAR(50) NOT NULL,
                UNIQUE(guild_id, name)
            );

            CREATE TABLE IF NOT EXISTS escalation_rules (
                id             SERIAL PRIMARY KEY,
                category_id    INT NOT NULL REFERENCES warn_categories(id) ON DELETE CASCADE,
                offense_number INT NOT NULL,
                punishment     VARCHAR(16) NOT NULL,
                duration       TEXT,
                UNIQUE(category_id, offense_number)
            );

            CREATE TABLE IF NOT EXISTS cases (
                case_id    SERIAL PRIMARY KEY,
                guild_id   BIGINT NOT NULL,
                user_id    BIGINT NOT NULL,
                mod_id     BIGINT NOT NULL,
                type       VARCHAR(16) NOT NULL,
                category   VARCHAR(50),
                reason     TEXT,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );

            CREATE TABLE IF NOT EXISTS tempbans (
                guild_id   BIGINT NOT NULL,
                user_id    BIGINT NOT NULL,
                expires_at TIMESTAMPTZ NOT NULL,
                PRIMARY KEY (guild_id, user_id)
            );

            CREATE INDEX IF NOT EXISTS idx_cases_guild      ON cases(guild_id);
            CREATE INDEX IF NOT EXISTS idx_cases_guild_user ON cases(guild_id, user_id);
        """)
