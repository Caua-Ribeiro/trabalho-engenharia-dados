"""Cria o schema `universidade` e carrega os dados do dump no banco (RDS)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from db import get_connection  # noqa: E402

DUMP = os.path.join(os.path.dirname(__file__), "..", "sql", "universidade-dump-engdados.sql")

if __name__ == "__main__":
    conn = get_connection()
    with open(DUMP, encoding="utf-8") as f, conn.cursor() as cur:
        cur.execute(f.read())
    with conn.cursor() as cur:  # o dump insere turmas com id explícito: alinha a sequence
        cur.execute("SELECT setval('universidade.seq_turma', (SELECT MAX(id_turma) FROM universidade.turma))")
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM universidade.usuario")
        print("Dump carregado. Usuários:", cur.fetchone()[0])
    conn.close()
