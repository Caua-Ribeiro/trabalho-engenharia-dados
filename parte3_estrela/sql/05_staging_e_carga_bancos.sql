

-- ------------------------------------------------ staging PostgreSQL (TEXT)
CREATE TABLE IF NOT EXISTS stg.pg_departamento (cod_depto TEXT, nome TEXT);
CREATE TABLE IF NOT EXISTS stg.pg_disciplina   (cod_disc TEXT, nome TEXT, creditos TEXT, depto_responsavel TEXT);
CREATE TABLE IF NOT EXISTS stg.pg_semestre     (ano TEXT, semestre TEXT);
CREATE TABLE IF NOT EXISTS stg.pg_professor    (mat_professor TEXT, nome TEXT, tipo_jornada_trabalho TEXT,
                                                formacao TEXT, departamento TEXT);
CREATE TABLE IF NOT EXISTS stg.pg_turma        (id_turma TEXT, cod_disc TEXT, numero TEXT, ano TEXT, semestre TEXT);
CREATE TABLE IF NOT EXISTS stg.pg_leciona      (id_turma TEXT, mat_professor TEXT);
CREATE TABLE IF NOT EXISTS stg.pg_cursa        (mat_estudante TEXT, id_turma TEXT, nota TEXT);

-- ------------------------------------------- staging MongoDB (1 JSON por doc)
CREATE TABLE IF NOT EXISTS stg.mongo_turmas        (json_doc TEXT);
CREATE TABLE IF NOT EXISTS stg.mongo_professores   (json_doc TEXT);
CREATE TABLE IF NOT EXISTS stg.mongo_usuarios      (json_doc TEXT);
CREATE TABLE IF NOT EXISTS stg.mongo_disciplinas   (json_doc TEXT);
CREATE TABLE IF NOT EXISTS stg.mongo_departamentos (json_doc TEXT);
CREATE TABLE IF NOT EXISTS stg.mongo_semestres     (json_doc TEXT);

-- Número vindo do JSON do Mongo: aceita 5, "5" e {"$numberLong": "5"} (formatos do driver).
CREATE OR REPLACE FUNCTION stg.mongo_num(x JSONB) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN x IS NULL THEN NULL
                WHEN jsonb_typeof(x) = 'object'
                     THEN COALESCE(x->>'$numberLong', x->>'$numberInt', x->>'$numberDouble', x->>'$numberDecimal')
                ELSE x #>> '{}' END
$$;

CREATE OR REPLACE VIEW stg.v_mongo_turmas AS        SELECT json_doc::JSONB AS j FROM stg.mongo_turmas;
CREATE OR REPLACE VIEW stg.v_mongo_professores AS   SELECT json_doc::JSONB AS j FROM stg.mongo_professores;
CREATE OR REPLACE VIEW stg.v_mongo_usuarios AS      SELECT json_doc::JSONB AS j FROM stg.mongo_usuarios;
CREATE OR REPLACE VIEW stg.v_mongo_disciplinas AS   SELECT json_doc::JSONB AS j FROM stg.mongo_disciplinas;
CREATE OR REPLACE VIEW stg.v_mongo_departamentos AS SELECT json_doc::JSONB AS j FROM stg.mongo_departamentos;
CREATE OR REPLACE VIEW stg.v_mongo_semestres AS     SELECT json_doc::JSONB AS j FROM stg.mongo_semestres;

-- Professor do Mongo com o nome vindo da coleção usuarios (ligação pelo cpf).
CREATE OR REPLACE VIEW stg.v_mongo_professor_nome AS
SELECT p.j->>'_id'                       AS mat_professor,
       stg.nome_padrao(u.j->>'nome')     AS nome,
       p.j->>'tipo_jornada_trabalho'     AS tipo_jornada_trabalho,
       p.j->>'formacao'                  AS formacao,
       p.j->>'departamento'              AS departamento
FROM stg.v_mongo_professores p
LEFT JOIN stg.v_mongo_usuarios u ON stg.mongo_num(u.j->'_id') = stg.mongo_num(p.j->'cpf');

-- =========================================================== PostgreSQL
CREATE OR REPLACE PROCEDURE estrela.carregar_postgres()
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO estrela.dim_departamento (cod_departamento, nome)
    SELECT DISTINCT ON (btrim(cod_depto)) btrim(cod_depto), btrim(nome)
    FROM stg.pg_departamento WHERE NULLIF(btrim(cod_depto), '') IS NOT NULL AND NULLIF(btrim(nome), '') IS NOT NULL
    ORDER BY btrim(cod_depto)
    ON CONFLICT (cod_departamento) DO NOTHING;

    INSERT INTO estrela.dim_disciplina (cod_disciplina, nome, cr_total, cod_departamento_responsavel)
    SELECT DISTINCT ON (btrim(cod_disc)) btrim(cod_disc), btrim(nome),
           COALESCE(NULLIF(btrim(creditos), ''), '0')::INT, NULLIF(btrim(depto_responsavel), '')
    FROM stg.pg_disciplina ORDER BY btrim(cod_disc)
    ON CONFLICT (cod_disciplina) DO NOTHING;

    INSERT INTO estrela.dim_semestre (ano, periodo, descricao)
    SELECT DISTINCT ano::INT, semestre::INT, ano::INT || '.' || semestre::INT FROM stg.pg_semestre
    ON CONFLICT (ano, periodo) DO NOTHING;

    INSERT INTO estrela.dim_professor
        (nome, tipo_jornada_trabalho, formacao, cod_departamento_lotacao, nome_departamento_lotacao)
    SELECT DISTINCT ON (stg.nome_padrao(p.nome))
           stg.nome_padrao(p.nome),
           CASE WHEN btrim(p.tipo_jornada_trabalho) IN ('20h','40h','DE') THEN btrim(p.tipo_jornada_trabalho)
                ELSE 'NÃO INFORMADO' END,
           COALESCE(NULLIF(btrim(p.formacao), ''), 'Não informado'),
           NULLIF(btrim(p.departamento), ''), dd.nome
    FROM stg.pg_professor p
    LEFT JOIN estrela.dim_departamento dd ON dd.cod_departamento = btrim(p.departamento)
    WHERE NULLIF(btrim(p.nome), '') IS NOT NULL
    ORDER BY stg.nome_padrao(p.nome)
    ON CONFLICT (nome) DO NOTHING;

    -- fato: turma x professor (turma sem professor em "leciona" fica com sk_professor = -1)
    INSERT INTO estrela.fato_turma
        (sk_professor, sk_disciplina, sk_departamento, sk_semestre, codigo_turma, origem,
         num_matriculados, media_notas, num_aprovados, num_reprovados)
    SELECT COALESCE(p.sk_professor, -1), d.sk_disciplina, COALESCE(dep.sk_departamento, -1), s.sk_semestre,
           'TURMA ' || lpad(btrim(t.numero), 2, '0'), 'POSTGRES',
           agg.n, agg.media,
           CASE WHEN agg.nn > 0 THEN agg.apr END, CASE WHEN agg.nn > 0 THEN agg.rep END
    FROM stg.pg_turma t
    JOIN estrela.dim_disciplina d ON d.cod_disciplina = btrim(t.cod_disc)
    JOIN estrela.dim_semestre s   ON s.ano = t.ano::INT AND s.periodo = t.semestre::INT
    LEFT JOIN stg.pg_leciona l    ON l.id_turma = t.id_turma
    LEFT JOIN stg.pg_professor pp ON pp.mat_professor = l.mat_professor
    LEFT JOIN estrela.dim_professor p ON p.nome = stg.nome_padrao(pp.nome)
    LEFT JOIN estrela.dim_departamento dep ON dep.cod_departamento = d.cod_departamento_responsavel
    CROSS JOIN LATERAL (
        SELECT count(*)::INT AS n,
               round(avg(NULLIF(btrim(c.nota), '')::NUMERIC), 2) AS media,
               count(NULLIF(btrim(c.nota), ''))::INT AS nn,
               (count(*) FILTER (WHERE NULLIF(btrim(c.nota), '')::NUMERIC >= 5))::INT AS apr,
               (count(*) FILTER (WHERE NULLIF(btrim(c.nota), '')::NUMERIC <  5))::INT AS rep
        FROM stg.pg_cursa c WHERE c.id_turma = t.id_turma) agg
    ON CONFLICT (sk_professor, sk_disciplina, sk_semestre, codigo_turma)
        WHERE origem IN ('POSTGRES','MONGODB') DO NOTHING;
END $$;

-- ============================================================== MongoDB
CREATE OR REPLACE PROCEDURE estrela.carregar_mongodb()
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO estrela.dim_departamento (cod_departamento, nome)
    SELECT DISTINCT ON (btrim(j->>'_id')) btrim(j->>'_id'), btrim(j->>'nome')
    FROM stg.v_mongo_departamentos WHERE NULLIF(btrim(j->>'_id'), '') IS NOT NULL AND NULLIF(btrim(j->>'nome'), '') IS NOT NULL
    ORDER BY btrim(j->>'_id')
    ON CONFLICT (cod_departamento) DO NOTHING;

    INSERT INTO estrela.dim_disciplina (cod_disciplina, nome, cr_total, cod_departamento_responsavel)
    SELECT DISTINCT ON (btrim(j->>'_id')) btrim(j->>'_id'), btrim(j->>'nome'),
           COALESCE(stg.mongo_num(j->'creditos'), '0')::INT, NULLIF(btrim(j->>'depto_responsavel'), '')
    FROM stg.v_mongo_disciplinas ORDER BY btrim(j->>'_id')
    ON CONFLICT (cod_disciplina) DO NOTHING;

    INSERT INTO estrela.dim_semestre (ano, periodo, descricao)
    SELECT DISTINCT stg.mongo_num(j->'ano')::INT, stg.mongo_num(j->'semestre')::INT,
           stg.mongo_num(j->'ano') || '.' || stg.mongo_num(j->'semestre')
    FROM stg.v_mongo_semestres
    ON CONFLICT (ano, periodo) DO NOTHING;

    INSERT INTO estrela.dim_professor
        (nome, tipo_jornada_trabalho, formacao, cod_departamento_lotacao, nome_departamento_lotacao)
    SELECT DISTINCT ON (pn.nome) pn.nome,
           CASE WHEN pn.tipo_jornada_trabalho IN ('20h','40h','DE') THEN pn.tipo_jornada_trabalho
                ELSE 'NÃO INFORMADO' END,
           COALESCE(pn.formacao, 'Não informado'), pn.departamento, dd.nome
    FROM stg.v_mongo_professor_nome pn
    LEFT JOIN estrela.dim_departamento dd ON dd.cod_departamento = pn.departamento
    WHERE pn.nome IS NOT NULL
    ORDER BY pn.nome
    ON CONFLICT (nome) DO NOTHING;

    INSERT INTO estrela.fato_turma
        (sk_professor, sk_disciplina, sk_departamento, sk_semestre, codigo_turma, origem,
         num_matriculados, media_notas, num_aprovados, num_reprovados)
    SELECT COALESCE(p.sk_professor, -1), d.sk_disciplina, COALESCE(dep.sk_departamento, -1), s.sk_semestre,
           'TURMA ' || lpad(stg.mongo_num(t.j->'numero'), 2, '0'), 'MONGODB',
           agg.n, agg.media,
           CASE WHEN agg.nn > 0 THEN agg.apr END, CASE WHEN agg.nn > 0 THEN agg.rep END
    FROM stg.v_mongo_turmas t
    JOIN estrela.dim_disciplina d ON d.cod_disciplina = btrim(t.j->>'cod_disc')
    JOIN estrela.dim_semestre s   ON s.ano = stg.mongo_num(t.j->'ano')::INT
                                 AND s.periodo = stg.mongo_num(t.j->'semestre')::INT
    LEFT JOIN LATERAL jsonb_array_elements_text(COALESCE(t.j->'professores', '[]'::JSONB)) AS pr(mat) ON TRUE
    LEFT JOIN stg.v_mongo_professor_nome pn ON pn.mat_professor = pr.mat
    LEFT JOIN estrela.dim_professor p ON p.nome = pn.nome
    LEFT JOIN estrela.dim_departamento dep ON dep.cod_departamento = d.cod_departamento_responsavel
    CROSS JOIN LATERAL (
        SELECT count(*)::INT AS n,
               round(avg(z.nt), 2) AS media,
               count(z.nt)::INT AS nn,
               (count(*) FILTER (WHERE z.nt >= 5))::INT AS apr,
               (count(*) FILTER (WHERE z.nt <  5))::INT AS rep
        FROM (SELECT stg.mongo_num(m->'nota')::NUMERIC AS nt
              FROM jsonb_array_elements(COALESCE(t.j->'matriculas', '[]'::JSONB)) AS m) z) agg
    ON CONFLICT (sk_professor, sk_disciplina, sk_semestre, codigo_turma)
        WHERE origem IN ('POSTGRES','MONGODB') DO NOTHING;
END $$;

-- Ordem: PostgreSQL primeiro; o MongoDB só acrescenta o que ainda não existe.
CREATE OR REPLACE PROCEDURE estrela.carregar_bancos()
LANGUAGE plpgsql AS $$
BEGIN
    CALL estrela.carregar_postgres();
    CALL estrela.carregar_mongodb();
END $$;

GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA stg TO etl_user;
GRANT EXECUTE ON PROCEDURE estrela.carregar_postgres(), estrela.carregar_mongodb(),
                           estrela.carregar_bancos() TO etl_user;
