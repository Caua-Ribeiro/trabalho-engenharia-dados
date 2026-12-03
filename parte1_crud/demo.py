"""Demonstração para o relatório/apresentação: roda cada método do CRUD e
mostra o estado da tabela ANTES e DEPOIS, deixando o banco como estava."""
from datetime import date

import repositories as r
from app import show
from db import get_connection, cursor

CPF, MAT, ID_DISC = 99999999999, "P999", "COMP0196"


def titulo(t):
    print(f"\n{'=' * 70}\n{t}\n{'=' * 70}")


def main():
    conn = get_connection()

    # limpa restos de execuções anteriores
    r.professor_delete(conn, MAT)
    r.usuario_delete(conn, CPF)

    titulo("USUARIO - CREATE")
    show(r.usuario_create(conn, CPF, "Professor Demo", date(1990, 1, 15),
                          ["demo@ufs.br"], ["79999990000"], "profdemo", "senha123"))
    titulo("USUARIO - READ (por cpf)")
    show(r.usuario_get(conn, CPF))
    titulo("USUARIO - UPDATE (nome e e-mails)")
    show(r.usuario_update(conn, CPF, nome="Professor Demo Atualizado",
                          email=["demo@ufs.br", "demo2@ufs.br"]))

    titulo("PROFESSOR - CREATE")
    show(r.professor_create(conn, MAT, CPF, "DCOMP", "Mestrado", date(2024, 3, 1), "40h", 4000))
    titulo("PROFESSOR - READ (com nome do usuário)")
    show(r.professor_get(conn, MAT))
    titulo("PROFESSOR - UPDATE (formação, jornada, salário)")
    show(r.professor_update(conn, MAT, formacao="Doutorado", tipo_jornada_trabalho="DE", salario=9000))

    titulo("TURMA - CREATE (id_turma vem da sequence)")
    turma = r.turma_create(conn, ID_DISC, 99, 2019, 1)
    show(turma)
    idt = turma["id_turma"]
    titulo("TURMA - READ")
    show(r.turma_get(conn, idt))
    titulo("TURMA - UPDATE (numero 99 -> 98)")
    show(r.turma_update(conn, idt, numero=98))

    titulo("LECIONA - CREATE (professor demo leciona a turma)")
    show(r.leciona_create(conn, idt, MAT))
    titulo("LECIONA - READ")
    show(r.leciona_list(conn, id_turma=idt))
    titulo("LECIONA - UPDATE (troca o professor da turma para P100)")
    show(r.leciona_update(conn, idt, MAT, "P100"))
    show(r.leciona_list(conn, id_turma=idt))
    titulo("LECIONA - DELETE")
    show(r.leciona_delete(conn, idt, "P100"))
    show(r.leciona_list(conn, id_turma=idt))

    titulo("TURMA - DELETE")
    show(r.turma_delete(conn, idt))
    titulo("PROFESSOR - DELETE")
    show(r.professor_delete(conn, MAT))
    titulo("USUARIO - DELETE")
    show(r.usuario_delete(conn, CPF))

    titulo("TESTE DE RESTRIÇÕES (erros esperados)")
    for desc, fn in [
        ("CPF duplicado", lambda: r.usuario_create(conn, 11111111100, "Duplicado")),
        ("Formação fora do enum", lambda: r.professor_create(conn, "P998", None, None, "Livre-docência")),
        ("Departamento inexistente (FK)", lambda: r.professor_create(conn, "P998", None, "XXXXX")),
        ("Turma em semestre inexistente (FK)", lambda: r.turma_create(conn, ID_DISC, 1, 1900, 1)),
        ("Turma duplicada (UNIQUE)", lambda: r.turma_create(conn, "COMP0212", 1, 2017, 2)),
    ]:
        try:
            fn()
            print(f"  [!] {desc}: NÃO falhou")
        except Exception as e:
            print(f"  [ok] {desc}: {getattr(getattr(e, 'diag', None), 'message_primary', e)}")
    conn.close()


if __name__ == "__main__":
    main()
