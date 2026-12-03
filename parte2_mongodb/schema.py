"""Criação das coleções com $jsonSchema (not null, domínio, enum, CHECK) e índices
(chave primária = _id, UNIQUE). Integridade referencial fica em repositories.py."""
from pymongo import ASCENDING

# ------------------------------------------------------------ tipos reutilizáveis
def T(bson, nullable=False, **kw):
    bt = [bson] if isinstance(bson, str) else list(bson)
    if nullable:
        bt.append("null")
        if "enum" in kw:
            kw["enum"] = kw["enum"] + [None]
    return {"bsonType": bt[0] if len(bt) == 1 else bt, **kw}


def MAT(n=False):      return T("string", n, minLength=1, maxLength=7)          # domain matricula
def CPF(n=False):      return T(["int", "long"], n, minimum=0, maximum=9999999999999)  # NUMERIC(13)
def INT(n=True, **k):  return T(["int", "long"], n, **k)
def NUM(n=True, **k):  return T(["double", "int", "long", "decimal"], n, **k)
def STR(n=True, **k):  return T("string", n, **k)
def DATA(n=True):      return T("date", n)
def ARR(items):        return {"bsonType": "array", "items": items}
def OBJ(props, required):
    return {"bsonType": "object", "required": required, "properties": props,
            "additionalProperties": False}


STATUS = ["Ativo", "Cancelada", "Formando", "Graduado"]
GRAU = ["Bacharelado", "Licenciatura Plena"]
NIVEL = ["Graduação", "Mestrado", "Doutorado", "Lato"]
TURNO = ["Matutino", "Vespertino", "Noturno", "Turno Indefinido"]
FORMACAO = ["Graduação", "Especialização", "Mestrado", "Doutorado"]
JORNADA = ["20h", "40h", "DE"]

U = True  # índice unique


def idx(*campos, unique=False, partial=None):
    return {"keys": [(c, ASCENDING) for c in campos], "unique": unique, "partial": partial}


SCHEMAS = {
    "usuarios": dict(required=["_id", "nome"], props={
        "_id": CPF(), "nome": STR(False, minLength=1, maxLength=100), "data_nascimento": DATA(),
        "email": ARR(STR(False)), "telefone": ARR(STR(False)),
        "login": STR(maxLength=45), "senha": STR(maxLength=32)},
        indexes=[idx("login", unique=U, partial={"login": {"$type": "string"}})]),

    "professores": dict(required=["_id"], props={
        "_id": MAT(), "cpf": CPF(), "departamento": STR(minLength=1, maxLength=5),
        "formacao": STR(enum=FORMACAO), "data_admissao": DATA(),
        "tipo_jornada_trabalho": STR(enum=JORNADA), "salario": NUM()},
        indexes=[idx("cpf", unique=U, partial={"cpf": {"$type": "number"}}), idx("departamento")]),

    "departamentos": dict(required=["_id", "nome"], props={
        "_id": STR(False, minLength=1, maxLength=5), "nome": STR(False, minLength=1, maxLength=50),
        "chefe": MAT(True), "orcamento": NUM(minimum=0, exclusiveMinimum=True),  # CHECK orcamento > 0
        "comissal": NUM()}, indexes=[]),

    "cursos": dict(required=["_id", "nome", "turno"], props={
        "_id": INT(False, minimum=1), "nome": STR(False, minLength=1, maxLength=100),
        "grau": STR(enum=GRAU), "turno": STR(False, enum=TURNO),
        "campus": STR(maxLength=100), "nivel": STR(enum=NIVEL)},
        indexes=[idx("nome", "turno", "campus", "nivel", unique=U,   # uq_curso (NULL não conflita, como no PG)
                     partial={"campus": {"$type": "string"}, "nivel": {"$type": "string"}})]),

    "estudantes": dict(required=["_id"], props={
        "_id": MAT(), "cpf": CPF(), "mc": NUM(minimum=0, maximum=99), "ano_ingresso": INT(),
        "vinculos": ARR(OBJ({
            "id_vinculo": INT(False, minimum=1), "curso": INT(), "data_entrada": DATA(),
            "status": STR(enum=STATUS), "data_saida": DATA()}, ["id_vinculo"]))},
        indexes=[idx("cpf", unique=U, partial={"cpf": {"$type": "number"}}),
                 idx("vinculos.id_vinculo", unique=U, partial={"vinculos.id_vinculo": {"$type": "number"}}),
                 idx("vinculos.curso")]),

    "projetos": dict(required=["_id"], props={"_id": INT(False), "descricao": STR()}, indexes=[]),

    "planos": dict(required=["mat_estudante", "ano"], props={
        "_id": {"bsonType": "objectId"}, "id_projeto": INT(), "mat_professor": MAT(),
        "mat_estudante": MAT(False), "ano": INT(False)},
        indexes=[idx("mat_estudante", "ano", unique=U)]),   # pk_plano

    "disciplinas": dict(required=["_id", "nome"], props={
        "_id": STR(False, minLength=1, maxLength=8), "nome": STR(False, minLength=1, maxLength=40),
        "pre_req": STR(maxLength=8), "creditos": INT(minimum=1, maximum=11),  # CHECK 1<=creditos<12
        "depto_responsavel": STR(maxLength=5)}, indexes=[idx("depto_responsavel")]),

    "semestres": dict(required=["_id", "ano", "semestre"], props={
        "_id": STR(False), "ano": INT(False), "semestre": INT(False),
        "data_inicio": DATA(), "data_fom": DATA()},
        indexes=[idx("ano", "semestre", unique=U)]),

    "salas": dict(required=["_id"], props={"_id": INT(False), "descricao": STR()}, indexes=[]),

    "horarios": dict(required=["_id", "dia", "slot"], props={
        "_id": INT(False), "dia": STR(False, maxLength=15), "slot": INT(False)}, indexes=[]),

    # turma incorpora as tabelas leciona, cursa e alocacao
    "turmas": dict(required=["_id", "cod_disc"], props={
        "_id": INT(False), "cod_disc": STR(False, minLength=1, maxLength=8),
        "numero": INT(), "ano": INT(), "semestre": INT(),
        "professores": ARR(MAT()),                                           # leciona
        "matriculas": ARR(OBJ({"mat_estudante": MAT(), "nota": NUM()}, ["mat_estudante"])),  # cursa
        "alocacoes": ARR(OBJ({"id_horario": INT(False), "id_sala": INT()}, ["id_horario"]))},  # alocacao
        indexes=[idx("cod_disc", "numero", "semestre", "ano", unique=U),     # uq_turma
                 idx("professores"), idx("matriculas.mat_estudante"), idx("ano", "semestre")]),
}


def validator(spec):
    return {"$jsonSchema": {"bsonType": "object", "required": spec["required"],
                            "properties": spec["props"], "additionalProperties": False}}


def apply_schema(db, reset=False):
    existentes = set(db.list_collection_names())
    for nome, spec in SCHEMAS.items():
        if nome in existentes and reset:
            db.drop_collection(nome)
            existentes.discard(nome)
        if nome in existentes:
            db.command("collMod", nome, validator=validator(spec), validationLevel="strict")
        else:
            db.create_collection(nome, validator=validator(spec), validationAction="error")
        for i in spec["indexes"]:
            kw = {"unique": i["unique"]}
            if i["partial"]:
                kw["partialFilterExpression"] = i["partial"]
            db[nome].create_index(i["keys"], **kw)
