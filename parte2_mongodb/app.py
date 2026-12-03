"""CLI do CRUD MongoDB (Parte 2): usuario, estudante, vinculo e curso."""
import json
from datetime import date, datetime

from pymongo.errors import DuplicateKeyError, OperationFailure, PyMongoError

import repositories as r
from mongo_db import get_db


# ------------------------------------------------------------- utilitários
def ask(label, cast=str, required=True):
    while True:
        raw = input(f"  {label}{'' if required else ' (enter = vazio)'}: ").strip()
        if not raw:
            if required:
                print("  Campo obrigatório.")
                continue
            return None
        try:
            return cast(raw)
        except ValueError:
            print("  Valor inválido.")


def to_date(s):
    return date.fromisoformat(s)


def to_list(s):
    return [x.strip() for x in s.split(",") if x.strip()]


def _json(o):
    if isinstance(o, datetime):
        return o.date().isoformat() if o.time().isoformat() == "00:00:00" else o.isoformat()
    return str(o)


def show(res):
    if res is None:
        print("  (nenhum documento afetado/encontrado)")
        return
    docs = res if isinstance(res, list) else [res]
    if not docs:
        print("  (sem documentos)")
    for d in docs:
        print("  " + json.dumps(d, default=_json, ensure_ascii=False))
    print(f"  ({len(docs)} documento(s))")


def explain(e):
    """Traduz erro do $jsonSchema (code 121) em mensagem legível."""
    info = (e.details or {}).get("errInfo", {}).get("details", {})
    msgs = []

    def walk(n):
        if isinstance(n, dict):
            if n.get("operatorName") == "additionalProperties":
                msgs.append(f"campo(s) não permitido(s): {n.get('additionalProperties')}")
            if n.get("missingProperties"):
                msgs.append(f"campo(s) obrigatório(s) ausente(s): {n['missingProperties']}")
            if "propertyName" in n:
                msgs.append(f"campo '{n['propertyName']}' inválido "
                            f"({', '.join(str(x.get('operatorName')) + ' = ' + str(x.get('specifiedAs')) for x in n.get('details', []) if isinstance(x, dict))})")
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(info)
    return "; ".join(dict.fromkeys(msgs)) or "documento não atende ao $jsonSchema"


def run(fn, *a, **kw):
    try:
        show(fn(*a, **kw))
    except DuplicateKeyError as e:
        print(f"  ERRO (chave/UNIQUE duplicada): {e.details.get('errmsg', e)}")
    except OperationFailure as e:
        print(f"  ERRO (validação do schema): {explain(e)}" if e.code == 121 else f"  ERRO: {e}")
    except r.IntegrityError as e:
        print(f"  ERRO (integridade referencial): {e}")
    except (ValueError, PyMongoError) as e:
        print(f"  ERRO: {e}")


def ask_changes(campos):
    print("  Informe só os campos a alterar (enter = manter).")
    ch = {}
    for col, (label, cast) in campos.items():
        v = ask(label, cast, False)
        if v is not None:
            ch[col] = v
    return ch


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
    db = get_db()

    def u_update():
        cpf = ask("CPF", int)
        run(r.usuario_update, db, cpf, **ask_changes({
            "nome": ("Nome", str), "data_nascimento": ("Nascimento AAAA-MM-DD", to_date),
            "email": ("E-mails (vírgula)", to_list), "telefone": ("Telefones (vírgula)", to_list),
            "login": ("Login", str), "senha": ("Senha", str)}))

    usuario = {
        "1": ("Inserir", lambda: run(
            r.usuario_create, db, ask("CPF (só números)", int), ask("Nome"),
            ask("Nascimento AAAA-MM-DD", to_date, False), ask("E-mails (vírgula)", to_list, False),
            ask("Telefones (vírgula)", to_list, False), ask("Login", required=False),
            ask("Senha (máx. 32)", required=False))),
        "2": ("Listar", lambda: run(r.usuario_list, db)),
        "3": ("Buscar por CPF", lambda: run(r.usuario_get, db, ask("CPF", int))),
        "4": ("Atualizar", u_update),
        "5": ("Excluir", lambda: run(r.usuario_delete, db, ask("CPF", int)))}

    def e_update():
        mat = ask("Matrícula")
        run(r.estudante_update, db, mat, **ask_changes({
            "cpf": ("CPF", int), "mc": ("MC", float), "ano_ingresso": ("Ano de ingresso", int)}))

    estudante = {
        "1": ("Inserir", lambda: run(r.estudante_create, db, ask("Matrícula (máx. 7)"),
                                     ask("CPF do usuário", int, False), ask("MC", float, False),
                                     ask("Ano de ingresso", int, False))),
        "2": ("Listar", lambda: run(r.estudante_list, db)),
        "3": ("Buscar por matrícula", lambda: run(r.estudante_get, db, ask("Matrícula"))),
        "4": ("Atualizar", e_update),
        "5": ("Excluir", lambda: run(r.estudante_delete, db, ask("Matrícula")))}

    def v_update():
        idv = ask("id_vinculo", int)
        run(r.vinculo_update, db, idv, **ask_changes({
            "curso": ("id do curso", int), "data_entrada": ("Entrada AAAA-MM-DD", to_date),
            "status": ("Status (Ativo|Cancelada|Formando|Graduado)", str),
            "data_saida": ("Saída AAAA-MM-DD", to_date)}))

    vinculo = {
        "1": ("Inserir", lambda: run(r.vinculo_create, db, ask("Matrícula do estudante"),
                                     ask("id do curso", int), ask("Entrada AAAA-MM-DD", to_date, False),
                                     ask("Status (Ativo|Cancelada|Formando|Graduado)", str, False),
                                     ask("Saída AAAA-MM-DD", to_date, False))),
        "2": ("Listar (filtros opcionais)", lambda: run(r.vinculo_list, db, ask("Matrícula", str, False),
                                                        ask("id do curso", int, False))),
        "3": ("Buscar por id", lambda: run(r.vinculo_get, db, ask("id_vinculo", int))),
        "4": ("Atualizar", v_update),
        "5": ("Excluir", lambda: run(r.vinculo_delete, db, ask("id_vinculo", int)))}

    def c_update():
        idc = ask("id do curso", int)
        run(r.curso_update, db, idc, **ask_changes({
            "nome": ("Nome", str), "grau": ("Grau (Bacharelado|Licenciatura Plena)", str),
            "turno": ("Turno (Matutino|Vespertino|Noturno|Turno Indefinido)", str),
            "campus": ("Campus", str), "nivel": ("Nível (Graduação|Mestrado|Doutorado|Lato)", str)}))

    curso = {
        "1": ("Inserir", lambda: run(r.curso_create, db, ask("Nome"),
                                     ask("Turno (Matutino|Vespertino|Noturno|Turno Indefinido)"),
                                     ask("Grau (Bacharelado|Licenciatura Plena)", str, False),
                                     ask("Campus", str, False), ask("Nível (Graduação|Mestrado|Doutorado|Lato)", str, False))),
        "2": ("Listar", lambda: run(r.curso_list, db)),
        "3": ("Buscar por id", lambda: run(r.curso_get, db, ask("id do curso", int))),
        "4": ("Atualizar", c_update),
        "5": ("Excluir", lambda: run(r.curso_delete, db, ask("id do curso", int)))}

    menu("CRUD MONGODB", {"1": ("Usuário", lambda: menu("USUÁRIO", usuario)),
                          "2": ("Estudante", lambda: menu("ESTUDANTE", estudante)),
                          "3": ("Vínculo", lambda: menu("VÍNCULO", vinculo)),
                          "4": ("Curso", lambda: menu("CURSO", curso))})


if __name__ == "__main__":
    main()
