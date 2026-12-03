# Trabalho Prático de Engenharia de Dados

Disciplina de Engenharia de Dados – Prof. André Britto de Carvalho
Aluno: Cauã Ribeiro dos Anjos Costa

Aplicações sobre o esquema `universidade`: CRUD relacional (PostgreSQL), mapeamento e CRUD em NoSQL (MongoDB) e integração de dados em um esquema estrela com Apache Hop. PostgreSQL (RDS) e MongoDB (EC2) hospedados na AWS.

| Parte | Conteúdo | Tecnologias | Pasta |
|---|---|---|---|
| 1 | CRUD relacional: `usuario`, `professor`, `leciona`, `turma` | Python, PostgreSQL (RDS) | `parte1_crud/` |
| 2 | Mapeamento das 16 tabelas para o MongoDB e CRUD: `usuario`, `estudante`, `vinculo`, `curso` | Python, MongoDB (EC2) | `parte2_mongodb/` |
| 3 | Esquema estrela e ETL de três fontes (CSV da UFS, PostgreSQL, MongoDB) | Apache Hop 2.20, PostgreSQL | `parte3_estrela/` |

## Estrutura do repositório

```
trabalho-engenharia-dados/
├── README.md
├── .gitignore
├── dados_ufs/                      # 10 CSVs do dados.ufs.br (Parte 3)
├── parte1_crud/
│   ├── app.py  db.py  repositories.py  demo.py
│   ├── requirements.txt  .env.example
│   ├── scripts/init_db.py          # cria o schema e carrega o dump
│   └── sql/universidade-dump-engdados.sql
├── parte2_mongodb/
│   ├── app.py  mongo_db.py  repositories.py  schema.py
│   ├── migrate_from_postgres.py  demo.py
│   ├── requirements.txt  .env.example
│   ├── MAPEAMENTO.md               # pesquisa e mapeamento (resumo)
│   └── docs/relatorio_parte2.pdf   # relatório com o esquema de todas as coleções
└── parte3_estrela/
    ├── sql/   01 a 05              # banco, esquema estrela, staging e transformações
    ├── hop/   00 a 08 .hpl + etl_completo.hwf
   
```

## Configuração

Cada parte lê as credenciais de um arquivo `.env` na própria pasta. 
```bash
pip install -r requirements.txt     # dentro de parte1_crud/ e de parte2_mongodb/
```

Requisitos: Python 3.10+, acesso ao RDS (porta 5432) e ao MongoDB no EC2 (porta 27017), com o seu IP liberado nos Security Groups.

## Parte 1 – CRUD relacional

```bash
cd parte1_crud
python scripts/init_db.py   # cria o schema universidade e carrega o dump (também restaura o banco)
python app.py               # menu: 1 Usuário, 2 Professor, 3 Turma, 4 Leciona
python demo.py              # executa todas as operações e testa as restrições
```

- O dump insere turmas com `id_turma` explícito sem avançar a sequência; o código a sincroniza antes de inserir.
- Em `leciona` a chave é composta, então "atualizar" significa trocar o professor da turma.

## Parte 2 – MongoDB

```bash
cd parte2_mongodb
python migrate_from_postgres.py --reset   # cria coleções, validadores e índices e migra as 16 tabelas
python app.py                             # menu: 1 Usuário, 2 Estudante, 3 Vínculo, 4 Curso
python demo.py                            # executa as operações e testa as restrições
```

- 16 tabelas viram 12 coleções (`usuarios`, `professores`, `departamentos`, `cursos`, `estudantes`, `disciplinas`, `semestres`, `turmas`, `projetos`, `planos`, `salas`, `horarios`) mais `counters`. O vínculo fica dentro de `estudantes`; `leciona`, `cursa` e `alocacao` ficam dentro de `turmas`.
- Chave, UNIQUE, NOT NULL, domínio, enum e CHECK são garantidos por `$jsonSchema` e índices; a integridade referencial é verificada no código (`repositories.py`). Detalhes em `MAPEAMENTO.md` e no relatório.
- No Compass, o vínculo aparece dentro da coleção `estudantes` (não existe coleção `vinculos`).

## Parte 3 – Esquema estrela e ETL (Apache Hop)

**Modelo:** fato `fato_turma` (uma linha por turma × professor; matriculados, média, aprovados, reprovados) e dimensões `dim_professor`, `dim_disciplina`, `dim_departamento` e `dim_semestre`, no banco `dw_universidade`, schema `estrela`.

**1. Banco e tabelas (pgAdmin, com o usuário administrador do RDS)**

| Script | Onde executar |
|---|---|
| `sql/01_criar_database_e_usuario.sql` | banco `postgres` |
| `sql/02_esquema_estrela.sql` | banco `dw_universidade` |
| `sql/03_staging.sql`, `04_carga_estrela_csv.sql`, `05_staging_e_carga_bancos.sql` | banco `dw_universidade` |

**2. Caminho dos CSVs.** Os pipelines `01` a `04` apontam para a pasta `dados_ufs`. Para trocar o caminho em todos de uma vez, com o Hop fechado:

```powershell
# Windows (PowerShell), dentro de parte3_estrela\hop
Get-ChildItem *.hpl | ForEach-Object {
  $t = [IO.File]::ReadAllText($_.FullName) -replace 'C:/Users/cauaf/Downloads/trabalho-engenharia-dados/dados_ufs','C:/NOVO/CAMINHO/dados_ufs'
  [IO.File]::WriteAllText($_.FullName, $t, (New-Object Text.UTF8Encoding $false))
}
```
```bash
# Linux, dentro de parte3_estrela/hop
sed -i 's#C:/Users/cauaf/Downloads/trabalho-engenharia-dados/dados_ufs#/NOVO/CAMINHO/dados_ufs#g' *.hpl
```
Use barras normais e confira que os nomes dos CSVs estão em minúsculas (no Linux, maiúsculas e minúsculas diferem).

**3. Execução.** Abra `hop/etl_completo.hwf` e execute, ou rode os pipelines separadamente, nesta ordem:

| Ordem | Pipeline | Função |
|---|---|---|
| 0 | `00_reset_estrela` | esvazia o estrela e recria o membro "NÃO INFORMADO" (-1) de cada dimensão |
| 1 a 4 | `01_csv_unidades`, `02_csv_componentes`, `03_csv_docentes`, `04_csv_turmas` | CSVs → staging (`stg.*_csv`) |
| 5 | `05_transforma_csv_para_estrela` | `CALL estrela.carregar_csv()` |
| 6 | `06_postgres_extrai` | tabelas do PostgreSQL → `stg.pg_*` |
| 7 | `07_mongodb_extrai` | coleções do MongoDB (1 JSON por documento) → `stg.mongo_*` |
| 8 | `08_transforma_bancos_para_estrela` | `CALL estrela.carregar_bancos()` (PostgreSQL e depois MongoDB, sem duplicar) |

**4. Conferência** (com os dados originais, sem inserções feitas pelo CRUD):

| Tabela | Linhas |
|---|---|
| `dim_departamento` | 234 |
| `dim_disciplina` | 13.003 |
| `dim_semestre` | 30 |
| `dim_professor` | 3.226 |
| `fato_turma` | 93.356 (CSV 93.329 + PostgreSQL 27) |

## Vídeo de demonstração (Partes 1 e 2)

Link: https://drive.google.com/drive/folders/1gYfuj4aC-CkVNnI-CM3d6WrgYpv0_pZs?hl=pt-br

## Observações

- Arquitetura da Parte 3: o Hop extrai as fontes para o schema `stg` (staging) e a transformação roda em SQL, no próprio banco.
- Limitação conhecida: o professor é identificado pelo nome; no dump do PostgreSQL há 4 pares de professores homônimos, que viram um só na dimensão.
