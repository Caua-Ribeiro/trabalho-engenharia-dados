"""CLI do CRUD (Parte 1): usuario, professor, turma e leciona."""
from datetime import date

import psycopg2

import repositories as r
from db import get_connection


# ------------------------------------------------------------- utilitários
def ask(label, cast=str, required=True, default=None):
    while True:
        raw = input(f"  {label}{' (enter = vazio)' if not required else ''}: ").strip()
        if not raw:
            if required and default is None:
                print("  Campo obrigatório.")
                continue
            return default
        try:
            return cast(raw)
        except ValueError:
            print("  Valor inválido.")


def to_date(s):
    return date.fromisoformat(s)  # AAAA-MM-DD


def to_list(s):
    return [x.strip() for x in s.split(",") if x.strip()]


def show(rows):
    if rows is None:
        print("  (nenhum registro afetado/encontrado)")
        return
    rows = [rows] if isinstance(rows, dict) else rows
    if not rows:
        print("  (sem registros)")
        return
    cols = list(rows[0].keys())
    fmt = lambda v: "" if v is None else str(v)
    widths = {c: max(len(c), *(len(fmt(x[c])) for x in rows)) for c in cols}
    print("  " + " | ".join(c.ljust(widths[c]) for c in cols))
    print("  " + "-+-".join("-" * widths[c] for c in cols))
    for x in rows:
        print("  " + " | ".join(fmt(x[c]).ljust(widths[c]) for c in cols))
    print(f"  ({len(rows)} linha(s))")


def run(fn, *a, **kw):
    """Executa operação de banco tratando erros (FK, PK, CHECK, enum...)."""
    try:
        show(fn(*a, **kw))
    except psycopg2.Error as e:
        print(f"  ERRO do banco: {(e.diag.message_primary or str(e)).strip()}")
        if e.diag.message_detail:
            print(f"  Detalhe: {e.diag.message_detail}")
    except ValueError as e:
        print(f"  ERRO: {e}")


def ask_changes(campos):
    """campos: {coluna: (rótulo, cast)}; só inclui o que o usuário preencher."""
    print("  Informe só os campos a alterar (enter = manter).")
    ch = {}
    for col, (label, cast) in campos.items():
        v = ask(label, cast, required=False)
        if v is not None:
            ch[col] = v
    return ch


# -------------------------------------------------------------------- menus
def menu(title, options):
    while True:
        print(f"\n=== {title} ===")
        for k, (label, _) in options.items():
            print(f"  {k}) {label}")
        print("  0) Voltar")
        op = input("Opção: ").strip()
        if op == "0":
            return
        if op in options:
            options[op][1]()
        else:
            print("Opção inválida.")


def main():
    conn = get_connection()

    # ---- usuario
    def u_create():
        run(r.usuario_create, conn, ask("CPF (só números)", int), ask("Nome"),
            ask("Nascimento AAAA-MM-DD", to_date, False),
            ask("E-mails (separados por vírgula)", to_list, False),
            ask("Telefones (separados por vírgula)", to_list, False),
            ask("Login", required=False), ask("Senha (máx. 32)", required=False))

    def u_update():
        cpf = ask("CPF do usuário", int)
        ch = ask_changes({"nome": ("Nome", str), "data_nascimento": ("Nascimento", to_date),
                          "email": ("E-mails", to_list), "telefone": ("Telefones", to_list),
                          "login": ("Login", str), "senha": ("Senha", str)})
        run(r.usuario_update, conn, cpf, **ch)

    usuario = {"1": ("Inserir", u_create),
               "2": ("Listar", lambda: run(r.usuario_list, conn)),
               "3": ("Buscar por CPF", lambda: run(r.usuario_get, conn, ask("CPF", int))),
               "4": ("Atualizar", u_update),
               "5": ("Excluir", lambda: run(r.usuario_delete, conn, ask("CPF", int)))}

    # ---- professor
    def p_create():
        run(r.professor_create, conn, ask("Matrícula (máx. 7)"), ask("CPF do usuário", int, False),
            ask("Departamento (ex.: DCOMP)", required=False),
            ask("Formação (Graduação|Especialização|Mestrado|Doutorado)", required=False),
            ask("Admissão AAAA-MM-DD", to_date, False),
            ask("Jornada (20h|40h|DE)", required=False), ask("Salário", float, False))

    def p_update():
        mat = ask("Matrícula do professor")
        ch = ask_changes({"cpf": ("CPF", int), "departamento": ("Departamento", str),
                          "formacao": ("Formação", str), "data_admissao": ("Admissão", to_date),
                          "tipo_jornada_trabalho": ("Jornada", str), "salario": ("Salário", float)})
        run(r.professor_update, conn, mat, **ch)

    professor = {"1": ("Inserir", p_create),
                 "2": ("Listar", lambda: run(r.professor_list, conn)),
                 "3": ("Buscar por matrícula", lambda: run(r.professor_get, conn, ask("Matrícula"))),
                 "4": ("Atualizar", p_update),
                 "5": ("Excluir", lambda: run(r.professor_delete, conn, ask("Matrícula")))}

    # ---- turma
    def t_update():
        idt = ask("id_turma", int)
        ch = ask_changes({"cod_disc": ("Disciplina", str), "numero": ("Número", int),
                          "ano": ("Ano", int), "semestre": ("Semestre", int)})
        run(r.turma_update, conn, idt, **ch)

    turma = {"1": ("Inserir", lambda: run(r.turma_create, conn, ask("Cód. disciplina"),
                                          ask("Número", int), ask("Ano", int), ask("Semestre", int))),
             "2": ("Listar", lambda: run(r.turma_list, conn)),
             "3": ("Buscar por id", lambda: run(r.turma_get, conn, ask("id_turma", int))),
             "4": ("Atualizar", t_update),
             "5": ("Excluir", lambda: run(r.turma_delete, conn, ask("id_turma", int)))}

    # ---- leciona
    leciona = {"1": ("Inserir (professor leciona turma)",
                     lambda: run(r.leciona_create, conn, ask("id_turma", int), ask("Matrícula professor"))),
               "2": ("Listar (filtros opcionais)",
                     lambda: run(r.leciona_list, conn, ask("id_turma", int, False),
                                 ask("Matrícula professor", required=False))),
               "3": ("Atualizar (trocar professor da turma)",
                     lambda: run(r.leciona_update, conn, ask("id_turma", int),
                                 ask("Matrícula atual"), ask("Nova matrícula"))),
               "4": ("Excluir", lambda: run(r.leciona_delete, conn, ask("id_turma", int),
                                            ask("Matrícula professor")))}

    try:
        menu("CRUD UNIVERSIDADE", {
            "1": ("Usuário", lambda: menu("USUÁRIO", usuario)),
            "2": ("Professor", lambda: menu("PROFESSOR", professor)),
            "3": ("Turma", lambda: menu("TURMA", turma)),
            "4": ("Leciona", lambda: menu("LECIONA", leciona)),
        })
    finally:
        conn.close()


if __name__ == "__main__":
    main()
