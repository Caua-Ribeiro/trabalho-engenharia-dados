

-- Padroniza nomes de pessoas: MAIÚSCULAS, sem espaços sobrando (mantém acentos).
CREATE OR REPLACE FUNCTION stg.nome_padrao(t TEXT) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT regexp_replace(upper(btrim(t)), '\s+', ' ', 'g')
$$;

-- Igual à anterior, mas sem acentos (usada só para comparar nomes de componentes).
CREATE OR REPLACE FUNCTION stg.sem_acento(t TEXT) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT regexp_replace(
        translate(upper(btrim(t)), 'ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑ', 'AAAAAEEEEIIIIOOOOOUUUUCN'),
        '\s+', ' ', 'g')
$$;

-- Componentes curriculares de graduação (nível G).
CREATE OR REPLACE VIEW stg.v_componente_g AS
SELECT btrim(codigo) AS codigo, btrim(nome) AS nome,
       COALESCE(NULLIF(btrim(cr_total), ''), '0')::INT AS cr_total,
       NULLIF(btrim(departamento), '') AS departamento
FROM stg.componentes_csv
WHERE btrim(nivel) = 'G';

-- Turmas de graduação. Se o código também existe em outro nível (ex.: lato sensu),
-- a turma só vale quando o nome do componente bate com o de graduação.
CREATE OR REPLACE VIEW stg.v_turma_g AS
SELECT t.*, c.departamento AS departamento_disciplina
FROM stg.turmas_csv t
JOIN stg.v_componente_g c ON c.codigo = btrim(t.codigo_componente)
WHERE NOT EXISTS (SELECT 1 FROM stg.componentes_csv x
                  WHERE btrim(x.codigo) = btrim(t.codigo_componente) AND btrim(x.nivel) <> 'G')
   OR stg.sem_acento(t.componente_curricular) = stg.sem_acento(c.nome);

CREATE OR REPLACE PROCEDURE estrela.carregar_csv()
LANGUAGE plpgsql AS $$
BEGIN
    -- ---------------------------------------------------------- departamento
    INSERT INTO estrela.dim_departamento (cod_departamento, nome)
    SELECT DISTINCT ON (btrim(sigla)) btrim(sigla), btrim(nome)
    FROM stg.unidades_csv
    WHERE NULLIF(btrim(sigla), '') IS NOT NULL AND NULLIF(btrim(nome), '') IS NOT NULL
    ORDER BY btrim(sigla), id_unidade::INT
    ON CONFLICT (cod_departamento) DO NOTHING;

    -- ------------------------------------------------------------ disciplina
    INSERT INTO estrela.dim_disciplina (cod_disciplina, nome, cr_total, cod_departamento_responsavel)
    SELECT codigo, nome, cr_total, departamento
    FROM stg.v_componente_g
    ON CONFLICT (cod_disciplina) DO NOTHING;

    -- -------------------------------------------------------------- semestre
    INSERT INTO estrela.dim_semestre (ano, periodo, descricao)
    SELECT DISTINCT ano::INT, periodo::INT, ano::INT || '.' || periodo::INT
    FROM stg.v_turma_g
    ON CONFLICT (ano, periodo) DO NOTHING;

    -- ------------------------------------------------ professor (cadastro)
    INSERT INTO estrela.dim_professor
        (nome, tipo_jornada_trabalho, formacao, cod_departamento_lotacao, nome_departamento_lotacao)
    SELECT DISTINCT ON (stg.nome_padrao(d.nome))
           stg.nome_padrao(d.nome),
           CASE btrim(d.tipo_jornada_trabalho)
                WHEN 'DEDICAÇÃO EXCLUSIVA' THEN 'DE'
                WHEN '40 HORAS SEMANAIS'   THEN '40h'
                WHEN '20 HORAS SEMANAIS'   THEN '20h'
                ELSE 'NÃO INFORMADO' END,
           CASE btrim(d.formacao)
                WHEN 'DOUTORADO'      THEN 'Doutorado'
                WHEN 'MESTRADO'       THEN 'Mestrado'
                WHEN 'ESPECIALIZAÇÃO' THEN 'Especialização'
                WHEN 'GRADUAÇÃO'      THEN 'Graduação'
                WHEN 'PÓS-DOUTORADO'  THEN 'Pós-Doutorado'
                WHEN 'SEM TITULAÇÃO'  THEN 'Sem titulação'
                ELSE 'Não informado' END,
           u.sigla,
           NULLIF(btrim(d.lotacao), '')
    FROM stg.docentes_csv d
    LEFT JOIN LATERAL (SELECT btrim(sigla) AS sigla FROM stg.unidades_csv x
                       WHERE btrim(x.nome) = btrim(d.lotacao) LIMIT 1) u ON TRUE
    WHERE NULLIF(btrim(d.nome), '') IS NOT NULL
    ORDER BY stg.nome_padrao(d.nome)
    ON CONFLICT (nome) DO NOTHING;

    -- ------------------- professor (nomes que só aparecem nas turmas)
    INSERT INTO estrela.dim_professor (nome)
    SELECT DISTINCT stg.nome_padrao(n.nome)
    FROM stg.v_turma_g t
    CROSS JOIN LATERAL regexp_split_to_table(COALESCE(t.docentes, ''), ',') AS n(nome)
    WHERE btrim(n.nome) <> ''
    ON CONFLICT (nome) DO NOTHING;

    -- ----------------------------------------------------------------- fato
    INSERT INTO estrela.fato_turma
        (sk_professor, sk_disciplina, sk_departamento, sk_semestre,
         codigo_turma, origem, num_matriculados)
    SELECT p.sk_professor, d.sk_disciplina, COALESCE(dep.sk_departamento, -1), s.sk_semestre,
           btrim(t.codigo_turma), 'CSV', COALESCE(NULLIF(btrim(t.matriculados), ''), '0')::INT
    FROM stg.v_turma_g t
    CROSS JOIN LATERAL regexp_split_to_table(
          COALESCE(NULLIF(btrim(t.docentes), ''), 'NÃO INFORMADO'), ',') AS n(nome)
    JOIN estrela.dim_professor p   ON p.nome = stg.nome_padrao(n.nome)
    JOIN estrela.dim_disciplina d  ON d.cod_disciplina = btrim(t.codigo_componente)
    JOIN estrela.dim_semestre s    ON s.ano = t.ano::INT AND s.periodo = t.periodo::INT
    LEFT JOIN estrela.dim_departamento dep ON dep.cod_departamento = d.cod_departamento_responsavel
    WHERE btrim(n.nome) <> '';
END $$;

GRANT SELECT ON ALL TABLES IN SCHEMA stg TO etl_user;
GRANT EXECUTE ON PROCEDURE estrela.carregar_csv() TO etl_user;
