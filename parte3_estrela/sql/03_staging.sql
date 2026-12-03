
CREATE SCHEMA IF NOT EXISTS stg;

CREATE TABLE IF NOT EXISTS stg.unidades_csv (
    id_unidade TEXT,
    nome TEXT,
    sigla TEXT,
    sigla_academica TEXT,
    id_unidade_responsavel TEXT,
    unidade_responsavel TEXT,
    id_unidade_gestora TEXT,
    unidade_gestora TEXT,
    id_gestora_academica TEXT,
    unidade_gestora_academica TEXT,
    tipo_organizacional TEXT,
    tipo_academica TEXT
);

CREATE TABLE IF NOT EXISTS stg.componentes_csv (
    id_componente TEXT,
    nivel TEXT,
    tipo_componente TEXT,
    codigo TEXT,
    nome TEXT,
    departamento TEXT,
    codigo_antigo TEXT,
    ch_total TEXT,
    cr_total TEXT,
    ch_aula TEXT,
    ch_laboratorio TEXT,
    ch_estagio TEXT,
    ch_dedicada_docente TEXT,
    ch_ead TEXT,
    equivalencia TEXT,
    pre_requisito TEXT,
    co_requisito TEXT,
    ementa TEXT,
    bibliografia TEXT,
    curso TEXT,
    ativo TEXT,
    num_unidades TEXT,
    tem_orientador TEXT,
    aceita_subturma TEXT,
    permite_horario_flexivel TEXT,
    permite_horario_docente_flexivel TEXT,
    conteudo_variavel TEXT,
    eminentemente_pratica TEXT
);

CREATE TABLE IF NOT EXISTS stg.docentes_csv (
    siape TEXT,
    nome TEXT,
    tipo_jornada_trabalho TEXT,
    formacao TEXT,
    vinculo TEXT,
    categoria TEXT,
    classe_funcional TEXT,
    lotacao TEXT,
    data_admissao TEXT
);

CREATE TABLE IF NOT EXISTS stg.turmas_csv (
    componente_curricular TEXT,
    codigo_componente TEXT,
    codigo_turma TEXT,
    campus_turma TEXT,
    local TEXT,
    ano TEXT,
    periodo TEXT,
    data_inicio TEXT,
    data_fim TEXT,
    docentes TEXT,
    descricao_horario TEXT,
    total_solicitacoes TEXT,
    capacidade_aluno TEXT,
    matriculados TEXT,
    tipo TEXT,
    data_consolidacao TEXT,
    situacao_turma TEXT,
    modalidade_educacao TEXT
);

GRANT USAGE ON SCHEMA stg TO etl_user;
GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA stg TO etl_user;
