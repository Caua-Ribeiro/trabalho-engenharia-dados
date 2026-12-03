"""CRUD das estruturas usuario, estudante, vinculo (embutido em estudante) e curso."""
from pymongo import ReturnDocument

from mongo_db import clean, next_seq, to_dt


class IntegrityError(Exception):
    """Violação de integridade referencial (checada na aplicação)."""


def _datas(d):
    return {k: to_dt(v) for k, v in d.items()}


# ---------------------------------------------------------------- USUARIO
USUARIO_EDITAVEIS = {"nome", "data_nascimento", "email", "telefone", "login", "senha"}


def usuario_create(db, cpf, nome, data_nascimento=None, email=None, telefone=None, login=None, senha=None):
    d = clean({"_id": cpf, "nome": nome, "data_nascimento": to_dt(data_nascimento),
               "email": email, "telefone": telefone, "login": login, "senha": senha})
    db.usuarios.insert_one(d)
    return d


def usuario_get(db, cpf):
    return db.usuarios.find_one({"_id": cpf})


def usuario_list(db):
    return list(db.usuarios.find().sort("_id"))


def usuario_update(db, cpf, **changes):
    _check_fields(changes, USUARIO_EDITAVEIS)
    return db.usuarios.find_one_and_update({"_id": cpf}, {"$set": _datas(changes)},
                                           return_document=ReturnDocument.AFTER)


def usuario_delete(db, cpf):
    """ON DELETE SET NULL: estudantes/professores que apontam para o cpf perdem a referência."""
    d = db.usuarios.find_one_and_delete({"_id": cpf})
    if d:
        e = db.estudantes.update_many({"cpf": cpf}, {"$unset": {"cpf": ""}}).modified_count
        p = db.professores.update_many({"cpf": cpf}, {"$unset": {"cpf": ""}}).modified_count
        d["_efeito"] = {"estudantes_com_cpf_removido": e, "professores_com_cpf_removido": p}
    return d


# -------------------------------------------------------------- ESTUDANTE
ESTUDANTE_EDITAVEIS = {"cpf", "mc", "ano_ingresso"}


def _exige_usuario(db, cpf):
    if cpf is not None and not db.usuarios.count_documents({"_id": cpf}, limit=1):
        raise IntegrityError(f"FK violada: usuário com cpf {cpf} não existe")


def estudante_create(db, mat_estudante, cpf=None, mc=None, ano_ingresso=None):
    _exige_usuario(db, cpf)
    d = clean({"_id": mat_estudante, "cpf": cpf, "mc": mc, "ano_ingresso": ano_ingresso})
    d["vinculos"] = []
    db.estudantes.insert_one(d)
    return d


def estudante_get(db, mat):
    return db.estudantes.find_one({"_id": mat})


def estudante_list(db):
    return list(db.estudantes.find().sort("_id"))


def estudante_update(db, mat, **changes):
    _check_fields(changes, ESTUDANTE_EDITAVEIS)
    _exige_usuario(db, changes.get("cpf"))
    return db.estudantes.find_one_and_update({"_id": mat}, {"$set": changes},
                                             return_document=ReturnDocument.AFTER)


def estudante_delete(db, mat):
    """Vínculos (embutidos) saem junto; ON DELETE CASCADE de cursa -> remove das turmas."""
    d = db.estudantes.find_one_and_delete({"_id": mat})
    if d:
        n = db.turmas.update_many({"matriculas.mat_estudante": mat},
                                  {"$pull": {"matriculas": {"mat_estudante": mat}}}).modified_count
        d["_efeito"] = {"turmas_com_matricula_removida": n}
    return d


# ---------------------------------------------------------------- VINCULO
VINCULO_EDITAVEIS = {"curso", "data_entrada", "status", "data_saida"}


def _exige_curso(db, curso):
    if curso is not None and not db.cursos.count_documents({"_id": curso}, limit=1):
        raise IntegrityError(f"FK violada: curso {curso} não existe")


def vinculo_create(db, mat_estudante, curso, data_entrada=None, status=None, data_saida=None):
    if not db.estudantes.count_documents({"_id": mat_estudante}, limit=1):
        raise IntegrityError(f"FK violada: estudante {mat_estudante} não existe")
    _exige_curso(db, curso)
    v = clean({"id_vinculo": next_seq(db, "vinculo"), "curso": curso, "data_entrada": to_dt(data_entrada),
               "status": status, "data_saida": to_dt(data_saida)})
    db.estudantes.update_one({"_id": mat_estudante}, {"$push": {"vinculos": v}})
    return {"mat_estudante": mat_estudante, **v}


def vinculo_get(db, id_vinculo):
    d = db.estudantes.find_one({"vinculos.id_vinculo": id_vinculo}, {"vinculos.$": 1})
    return {"mat_estudante": d["_id"], **d["vinculos"][0]} if d else None


def vinculo_list(db, mat_estudante=None, curso=None):
    filtro = {}
    if mat_estudante:
        filtro["_id"] = mat_estudante
    if curso is not None:
        filtro["vinculos.curso"] = curso
    pipe = [{"$match": filtro}, {"$unwind": "$vinculos"}]
    if curso is not None:
        pipe.append({"$match": {"vinculos.curso": curso}})
    pipe += [{"$replaceRoot": {"newRoot": {"$mergeObjects": [{"mat_estudante": "$_id"}, "$vinculos"]}}},
             {"$sort": {"id_vinculo": 1}}]
    return list(db.estudantes.aggregate(pipe))


def vinculo_update(db, id_vinculo, **changes):
    _check_fields(changes, VINCULO_EDITAVEIS)
    _exige_curso(db, changes.get("curso"))
    sets = {f"vinculos.$.{k}": v for k, v in _datas(changes).items()}
    if db.estudantes.update_one({"vinculos.id_vinculo": id_vinculo}, {"$set": sets}).matched_count == 0:
        return None
    return vinculo_get(db, id_vinculo)


def vinculo_delete(db, id_vinculo):
    v = vinculo_get(db, id_vinculo)
    if v:
        db.estudantes.update_one({"vinculos.id_vinculo": id_vinculo},
                                 {"$pull": {"vinculos": {"id_vinculo": id_vinculo}}})
    return v


# ------------------------------------------------------------------ CURSO
CURSO_EDITAVEIS = {"nome", "grau", "turno", "campus", "nivel"}


def curso_create(db, nome, turno, grau=None, campus=None, nivel=None):
    d = clean({"_id": next_seq(db, "curso"), "nome": nome, "grau": grau, "turno": turno,
               "campus": campus, "nivel": nivel})
    db.cursos.insert_one(d)
    return d


def curso_get(db, id_curso):
    return db.cursos.find_one({"_id": id_curso})


def curso_list(db):
    return list(db.cursos.find().sort("_id"))


def curso_update(db, id_curso, **changes):
    _check_fields(changes, CURSO_EDITAVEIS)
    return db.cursos.find_one_and_update({"_id": id_curso}, {"$set": changes},
                                         return_document=ReturnDocument.AFTER)


def curso_delete(db, id_curso):
    """ON DELETE SET NULL: vínculos que apontavam para o curso ficam com curso = null."""
    d = db.cursos.find_one_and_delete({"_id": id_curso})
    if d:
        n = db.estudantes.update_many({"vinculos.curso": id_curso},
                                      {"$set": {"vinculos.$[v].curso": None}},
                                      array_filters=[{"v.curso": id_curso}]).modified_count
        d["_efeito"] = {"estudantes_com_vinculo_anulado": n}
    return d


def _check_fields(changes, permitidos):
    invalidos = set(changes) - permitidos
    if invalidos:
        raise ValueError(f"Campos não editáveis: {', '.join(sorted(invalidos))}")
    if not changes:
        raise ValueError("Nenhum campo informado para atualizar.")
