"""Conexão com o PostgreSQL (RDS na AWS) e helpers de execução."""
import os
from contextlib import contextmanager

import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv()

SCHEMA = "universidade"


def get_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "postgres"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        sslmode=os.getenv("DB_SSLMODE", "prefer"),
        options=f"-c search_path={SCHEMA},public",
    )


@contextmanager
def cursor(conn):
    """Cursor que devolve dicts; faz commit no sucesso e rollback no erro."""
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def build_update(table, key_cols, key_vals, changes, allowed):
    """Monta UPDATE parametrizado, aceitando só colunas da lista `allowed`."""
    invalid = set(changes) - set(allowed)
    if invalid:
        raise ValueError(f"Campos não editáveis: {', '.join(sorted(invalid))}")
    if not changes:
        raise ValueError("Nenhum campo informado para atualizar.")
    sets = ", ".join(f"{c} = %s" for c in changes)
    where = " AND ".join(f"{c} = %s" for c in key_cols)
    sql = f"UPDATE {table} SET {sets} WHERE {where} RETURNING *"
    return sql, [*changes.values(), *key_vals]
