"""CRUD das tabelas usuario, professor, turma e leciona (schema universidade)."""
from db import build_update, cursor

# ---------------------------------------------------------------- USUARIO
USUARIO_EDITAVEIS = ["nome", "data_nascimento", "email", "telefone", "login", "senha"]


def usuario_create(conn, cpf, nome, data_nascimento=None, email=None,
                   telefone=None, login=None, senha=None):
    with cursor(conn) as cur:
        cur.execute(
            """INSERT INTO usuario (cpf, nome, data_nascimento, email, telefone, login, senha)
               VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (cpf, nome, data_nascimento, email, telefone, login, senha),
        )
        return cur.fetchone()


def usuario_get(conn, cpf):
    with cursor(conn) as cur:
        cur.execute("SELECT * FROM usuario WHERE cpf = %s", (cpf,))
        return cur.fetchone()


def usuario_list(conn):
    with cursor(conn) as cur:
        cur.execute("SELECT * FROM usuario ORDER BY cpf")
        return cur.fetchall()


def usuario_update(conn, cpf, **changes):
    sql, params = build_update("usuario", ["cpf"], [cpf], changes, USUARIO_EDITAVEIS)
    with cursor(conn) as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def usuario_delete(conn, cpf):
    # FK professor/estudante -> usuario é ON DELETE SET NULL
    with cursor(conn) as cur:
        cur.execute("DELETE FROM usuario WHERE cpf = %s RETURNING *", (cpf,))
        return cur.fetchone()


# -------------------------------------------------------------- PROFESSOR
PROFESSOR_EDITAVEIS = ["cpf", "departamento", "formacao", "data_admissao",
                       "tipo_jornada_trabalho", "salario"]


def professor_create(conn, mat_professor, cpf=None, departamento=None, formacao=None,
                     data_admissao=None, tipo_jornada_trabalho=None, salario=None):
    with cursor(conn) as cur:
        cur.execute(
            """INSERT INTO professor (mat_professor, cpf, departamento, formacao,
                                      data_admissao, tipo_jornada_trabalho, salario)
               VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (mat_professor, cpf, departamento, formacao, data_admissao,
             tipo_jornada_trabalho, salario),
        )
        return cur.fetchone()


def professor_get(conn, mat_professor):
    with cursor(conn) as cur:
        cur.execute(
            """SELECT p.*, u.nome FROM professor p
               LEFT JOIN usuario u ON u.cpf = p.cpf
               WHERE p.mat_professor = %s""", (mat_professor,))
        return cur.fetchone()


def professor_list(conn):
    with cursor(conn) as cur:
        cur.execute(
            """SELECT p.*, u.nome FROM professor p
               LEFT JOIN usuario u ON u.cpf = p.cpf
               ORDER BY p.mat_professor""")
        return cur.fetchall()


def professor_update(conn, mat_professor, **changes):
    sql, params = build_update("professor", ["mat_professor"], [mat_professor],
                               changes, PROFESSOR_EDITAVEIS)
    with cursor(conn) as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def professor_delete(conn, mat_professor):
    # leciona -> CASCADE; departamento.chefe -> SET NULL
    with cursor(conn) as cur:
        cur.execute("DELETE FROM professor WHERE mat_professor = %s RETURNING *",
                    (mat_professor,))
        return cur.fetchone()


# ------------------------------------------------------------------ TURMA
TURMA_EDITAVEIS = ["cod_disc", "numero", "ano", "semestre"]


def turma_create(conn, cod_disc, numero, ano, semestre):
    """id_turma é gerado pela sequence seq_turma (DEFAULT da coluna).

    O dump insere turmas com id explícito sem avançar a sequence; por isso ela é
    sincronizada com o MAX(id_turma) antes do INSERT para evitar violação de PK.
    """
    with cursor(conn) as cur:
        cur.execute(
            "SELECT setval('seq_turma', (SELECT MAX(id_turma) FROM turma)) "
            "WHERE EXISTS (SELECT 1 FROM turma)"
        )
        cur.execute(
            """INSERT INTO turma (cod_disc, numero, ano, semestre)
               VALUES (%s,%s,%s,%s) RETURNING *""",
            (cod_disc, numero, ano, semestre),
        )
        return cur.fetchone()


def turma_get(conn, id_turma):
    with cursor(conn) as cur:
        cur.execute("SELECT * FROM turma WHERE id_turma = %s", (id_turma,))
        return cur.fetchone()


def turma_list(conn):
    with cursor(conn) as cur:
        cur.execute("SELECT * FROM turma ORDER BY id_turma")
        return cur.fetchall()


def turma_update(conn, id_turma, **changes):
    sql, params = build_update("turma", ["id_turma"], [id_turma], changes, TURMA_EDITAVEIS)
    with cursor(conn) as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def turma_delete(conn, id_turma):
    # leciona/cursa -> ON DELETE CASCADE
    with cursor(conn) as cur:
        cur.execute("DELETE FROM turma WHERE id_turma = %s RETURNING *", (id_turma,))
        return cur.fetchone()


# --------------------------------------------------------------- LECIONA
def leciona_create(conn, id_turma, mat_professor):
    with cursor(conn) as cur:
        cur.execute(
            "INSERT INTO leciona (id_turma, mat_professor) VALUES (%s,%s) RETURNING *",
            (id_turma, mat_professor),
        )
        return cur.fetchone()


def leciona_list(conn, id_turma=None, mat_professor=None):
    sql = """SELECT l.*, u.nome AS professor, t.cod_disc, t.ano, t.semestre
             FROM leciona l
             JOIN turma t ON t.id_turma = l.id_turma
             JOIN professor p ON p.mat_professor = l.mat_professor
             LEFT JOIN usuario u ON u.cpf = p.cpf WHERE TRUE"""
    params = []
    if id_turma is not None:
        sql += " AND l.id_turma = %s"
        params.append(id_turma)
    if mat_professor:
        sql += " AND l.mat_professor = %s"
        params.append(mat_professor)
    with cursor(conn) as cur:
        cur.execute(sql + " ORDER BY l.id_turma, l.mat_professor", params)
        return cur.fetchall()


def leciona_update(conn, id_turma, mat_professor_atual, novo_mat_professor):
    """A PK é (id_turma, mat_professor): 'atualizar' = trocar o professor da turma."""
    with cursor(conn) as cur:
        cur.execute(
            """UPDATE leciona SET mat_professor = %s
               WHERE id_turma = %s AND mat_professor = %s RETURNING *""",
            (novo_mat_professor, id_turma, mat_professor_atual),
        )
        return cur.fetchone()


def leciona_delete(conn, id_turma, mat_professor):
    with cursor(conn) as cur:
        cur.execute(
            "DELETE FROM leciona WHERE id_turma = %s AND mat_professor = %s RETURNING *",
            (id_turma, mat_professor),
        )
        return cur.fetchone()
