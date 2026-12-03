"""Migra TODAS as tabelas do schema `universidade` (PostgreSQL) para o MongoDB.

Uso: python migrate_from_postgres.py [--reset]
 --reset  apaga e recria as coleções antes de carregar (idempotente).
Origem: variáveis DB_* ; destino: MONGO_URI / MONGO_DB.
"""
import os
import sys
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

import psycopg2
import psycopg2.extras

from mongo_db import get_db
from schema import apply_schema


def conv(v):
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, date) and not isinstance(v, datetime):
        return datetime(v.year, v.month, v.day)
    return v


def doc(row, **extra):
    d = {k: conv(v) for k, v in row.items() if v is not None}
    d.update(extra)
    return d


def pg_rows(cur, tabela, order):
    cur.execute(f"SELECT * FROM universidade.{tabela} ORDER BY {order}")
    return cur.fetchall()


def main(reset):
    pg = psycopg2.connect(host=os.getenv("DB_HOST", "localhost"), port=os.getenv("DB_PORT", "5432"),
                          dbname=os.getenv("DB_NAME", "postgres"), user=os.getenv("DB_USER", "postgres"),
                          password=os.getenv("DB_PASSWORD", ""), sslmode=os.getenv("DB_SSLMODE", "prefer"))
    cur = pg.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    db = get_db()
    apply_schema(db, reset=reset)
    out = {}

    def ren(row, pk, nome="_id"):
        row = dict(row)
        row[nome] = row.pop(pk)
        return row

    out["usuarios"] = [doc(ren(r, "cpf")) for r in pg_rows(cur, "usuario", "cpf")]
    out["professores"] = [doc(ren(r, "mat_professor")) for r in pg_rows(cur, "professor", "mat_professor")]
    out["departamentos"] = [doc(ren(r, "cod_depto")) for r in pg_rows(cur, "departamento", "cod_depto")]
    out["cursos"] = [doc(ren(r, "idcurso")) for r in pg_rows(cur, "curso", "idcurso")]
    out["projetos"] = [doc(ren(r, "id_projeto")) for r in pg_rows(cur, "projeto", "id_projeto")]
    out["planos"] = [doc(r) for r in pg_rows(cur, "plano", "mat_estudante, ano")]
    out["disciplinas"] = [doc(ren(r, "cod_disc")) for r in pg_rows(cur, "disciplina", "cod_disc")]
    out["semestres"] = [doc(r, _id=f"{r['ano']}-{r['semestre']}") for r in pg_rows(cur, "semestre", "ano, semestre")]
    out["salas"] = [doc(ren(r, "id_sala")) for r in pg_rows(cur, "sala", "id_sala")]
    out["horarios"] = [doc(ren(r, "id_horario")) for r in pg_rows(cur, "horario", "id_horario")]

    # estudante + vinculo (embutido)
    vinc = defaultdict(list)
    orfaos = 0
    for r in pg_rows(cur, "vinculo", "idvinculo"):
        if r["mat_estudante"] is None:
            orfaos += 1
            continue
        vinc[r["mat_estudante"]].append(doc({"id_vinculo": r["idvinculo"], "curso": r["curso"],
                                             "data_entrada": r["data_entrada"], "status": r["status"],
                                             "data_saida": r["data_saida"]}))
    out["estudantes"] = [doc(ren(r, "mat_estudante"), vinculos=vinc.get(r["mat_estudante"], []))
                         for r in pg_rows(cur, "estudante", "mat_estudante")]

    # turma + leciona + cursa + alocacao (embutidos)
    prof, matr, aloc = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in pg_rows(cur, "leciona", "id_turma, mat_professor"):
        prof[r["id_turma"]].append(r["mat_professor"])
    for r in pg_rows(cur, "cursa", "id_turma, mat_estudante"):
        matr[r["id_turma"]].append(doc({"mat_estudante": r["mat_estudante"], "nota": r["nota"]}))
    for r in pg_rows(cur, "alocacao", "id_turma, id_horario"):
        aloc[r["id_turma"]].append(doc({"id_horario": r["id_horario"], "id_sala": r["id_sala"]}))
    out["turmas"] = [doc(ren(r, "id_turma"), professores=prof[r["id_turma"]],
                         matriculas=matr[r["id_turma"]], alocacoes=aloc[r["id_turma"]])
                     for r in pg_rows(cur, "turma", "id_turma")]

    for nome, docs in out.items():
        if docs:
            db[nome].insert_many(docs)
        print(f"{nome:15s} {len(docs):4d} documentos")
    if orfaos:
        print(f"(aviso) {orfaos} vínculo(s) sem estudante não migrado(s)")

    # contadores (equivalente às SEQUENCES/SERIAL)
    for nome, docs, campo in [("curso", out["cursos"], "_id"),
                              ("vinculo", [v for e in out["estudantes"] for v in e["vinculos"]], "id_vinculo")]:
        db.counters.replace_one({"_id": nome}, {"_id": nome, "seq": max([d[campo] for d in docs] or [0])}, upsert=True)
    pg.close()


if __name__ == "__main__":
    main("--reset" in sys.argv)
