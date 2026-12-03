"""Demonstração para o relatório: executa cada método do CRUD mostrando o documento
resultante e testa as restrições (chave, FK, domínio, not null, enum, unique)."""
from datetime import date

import repositories as r
from app import explain, show
from mongo_db import get_db
from pymongo.errors import DuplicateKeyError, OperationFailure

CPF, MAT = 88888888888, "E999"


def t(txt):
    print(f"\n{'=' * 70}\n{txt}\n{'=' * 70}")


def limpa(db):
    r.estudante_delete(db, MAT)
    r.usuario_delete(db, CPF)
    db.cursos.delete_many({"nome": {"$in": ["Curso Demo", "Curso Demo 2"]}})


def main():
    db = get_db()
    limpa(db)

    t("CURSO - CREATE (id_curso vem do contador, como o SERIAL)")
    curso = r.curso_create(db, "Curso Demo", "Noturno", "Bacharelado", "São Cristóvão", "Graduação")
    show(curso)
    idc = curso["_id"]
    t("CURSO - READ");   show(r.curso_get(db, idc))
    t("CURSO - UPDATE (campus)"); show(r.curso_update(db, idc, campus="Itabaiana"))

    t("USUARIO - CREATE")
    show(r.usuario_create(db, CPF, "Estudante Demo", date(2002, 5, 20), ["demo@aluno.ufs.br"],
                          ["79988887777"], "estdemo", "senha123"))
    t("USUARIO - READ");   show(r.usuario_get(db, CPF))
    t("USUARIO - UPDATE (nome + e-mails)")
    show(r.usuario_update(db, CPF, nome="Estudante Demo Atualizado", email=["demo@aluno.ufs.br", "outro@mail.com"]))

    t("ESTUDANTE - CREATE");  show(r.estudante_create(db, MAT, CPF, 8, 2024))
    t("ESTUDANTE - READ");    show(r.estudante_get(db, MAT))
    t("ESTUDANTE - UPDATE (mc 8 -> 9)"); show(r.estudante_update(db, MAT, mc=9))

    t("VINCULO - CREATE (embutido em estudante)")
    v = r.vinculo_create(db, MAT, idc, date(2024, 3, 1), "Ativo")
    show(v)
    t("VINCULO - READ (por id) e LIST (do estudante)")
    show(r.vinculo_get(db, v["id_vinculo"]))
    show(r.vinculo_list(db, mat_estudante=MAT))
    t("VINCULO - UPDATE (status Ativo -> Formando)")
    show(r.vinculo_update(db, v["id_vinculo"], status="Formando"))

    t("CURSO - DELETE (SET NULL nos vínculos que apontam para ele)")
    show(r.curso_delete(db, idc))
    show(r.vinculo_get(db, v["id_vinculo"]))
    t("VINCULO - DELETE");   show(r.vinculo_delete(db, v["id_vinculo"]))
    show(r.estudante_get(db, MAT))
    t("ESTUDANTE - DELETE"); show(r.estudante_delete(db, MAT))
    t("USUARIO - DELETE");   show(r.usuario_delete(db, CPF))

    t("TESTE DE RESTRIÇÕES (erros esperados)")
    r.usuario_create(db, CPF, "Temp", login="temp")
    c2 = r.curso_create(db, "Curso Demo 2", "Noturno", None, "Campus X", "Lato")
    r.estudante_create(db, MAT, CPF)
    casos = [
        ("Chave primária: CPF duplicado", lambda: r.usuario_create(db, CPF, "Dup")),
        ("UNIQUE: login duplicado", lambda: r.usuario_create(db, CPF + 1, "Outro", login="temp")),
        ("NOT NULL: nome vazio/ausente (documento direto)", lambda: db.usuarios.insert_one({"_id": CPF + 2})),
        ("Domínio: nome com mais de 100 caracteres", lambda: r.usuario_create(db, CPF + 3, "x" * 101)),
        ("Domínio: matrícula com mais de 7 caracteres", lambda: r.estudante_create(db, "E12345678")),
        ("Domínio: mc fora de 0..99", lambda: r.estudante_update(db, MAT, mc=150)),
        ("Enum: status inválido", lambda: r.vinculo_create(db, MAT, c2["_id"], None, "Trancado")),
        ("Enum: turno inválido", lambda: r.curso_create(db, "Curso Demo", "Madrugada")),
        ("UNIQUE composto: curso repetido", lambda: r.curso_create(db, "Curso Demo 2", "Noturno", None, "Campus X", "Lato")),
        ("FK: estudante com cpf inexistente", lambda: r.estudante_create(db, "E998", 12345)),
        ("FK: vínculo com curso inexistente", lambda: r.vinculo_create(db, MAT, 9999)),
        ("FK: vínculo para estudante inexistente", lambda: r.vinculo_create(db, "E000", c2["_id"])),
    ]
    for desc, fn in casos:
        try:
            fn()
            print(f"  [!] {desc}: NÃO falhou")
        except DuplicateKeyError as e:
            print(f"  [ok] {desc}: duplicate key ({e.details['keyPattern']})")
        except OperationFailure as e:
            print(f"  [ok] {desc}: {explain(e) if e.code == 121 else e}")
        except r.IntegrityError as e:
            print(f"  [ok] {desc}: {e}")
    limpa(db)
    r.curso_delete(db, c2["_id"])


if __name__ == "__main__":
    main()
