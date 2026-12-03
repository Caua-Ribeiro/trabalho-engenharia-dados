# Parte 2 – Projeto Lógico NoSQL (MongoDB)

## 1. Pesquisa: SGBDs NoSQL e escolha

| Modelo | Exemplos | Estrutura | Adequação ao esquema `universidade` |
|---|---|---|---|
| Chave-valor | Redis, DynamoDB | chave → valor opaco | Fraco: o esquema tem muitas consultas por atributo e relacionamentos |
| Colunas largas | Cassandra, HBase | linhas com famílias de colunas | Exige modelar por consulta; pouco natural para CRUD geral |
| Grafo | Neo4j | nós e arestas | Bom para pré-requisitos, mas o restante é tabular/hierárquico |
| **Documentos** | **MongoDB**, CouchDB | documentos JSON/BSON em coleções | **Bom**: entidades com arrays (e-mail, telefone), agregados 1:N e validação de schema |

**Escolha: MongoDB**. Recursos usados: `$jsonSchema` (validação), índices unique/parciais, arrays e subdocumentos, `$push/$pull`, operador posicional e `arrayFilters`.

## 2. Método de mapeamento

Regras (modelagem orientada a agregados + guia de design do MongoDB):
1. Toda entidade vira uma **coleção**; a chave primária vira `_id` (chaves compostas viram índice unique).
2. Atributos multivalorados (`email`, `telefone`) viram **arrays**.
3. Relacionamento **1:N com entidade fraca/dependente e cardinalidade pequena** → **embutir** (vínculo em estudante; leciona, cursa e alocacao em turma).
4. Relacionamento entre entidades independentes (professor–departamento, disciplina–departamento, estudante–usuário) → **referência** pelo identificador (como a FK).
5. Nomes de campos = nomes das colunas do PostgreSQL.

## 3. Mapeamento das 16 tabelas

| Tabela (PG) | Coleção | `_id` | Observação |
|---|---|---|---|
| usuario | `usuarios` | cpf (long) | `email`, `telefone` = arrays |
| professor | `professores` | mat_professor | `cpf`, `departamento` por referência |
| departamento | `departamentos` | cod_depto | `chefe` referencia professor |
| curso | `cursos` | idCurso (contador) | unique (nome, turno, campus, nivel) |
| estudante | `estudantes` | mat_estudante | **embute `vinculos[]`** |
| vinculo | embutido em `estudantes.vinculos` | `id_vinculo` | `{id_vinculo, curso(ref), data_entrada, status, data_saida}` |
| projeto | `projetos` | id_projeto | |
| plano | `planos` | ObjectId | unique (mat_estudante, ano); referencia projeto/professor/estudante |
| disciplina | `disciplinas` | cod_disc | `pre_req` (auto-referência), `depto_responsavel` |
| semestre | `semestres` | `"ano-semestre"` | unique (ano, semestre) |
| sala, horario | `salas`, `horarios` | id | |
| turma | `turmas` | id_turma | `cod_disc`, `ano`, `semestre` por referência |
| leciona | embutido em `turmas.professores[]` | | lista de matrículas |
| cursa | embutido em `turmas.matriculas[]` | | `{mat_estudante, nota}` |
| alocacao | embutido em `turmas.alocacoes[]` | | `{id_horario, id_sala}` |

**Por que vínculo dentro de estudante:** é sempre lido junto com o estudante, é pequeno e dependente dele. **Por que cursa/leciona dentro de turma:** a turma é o centro das consultas (alunos, notas, professores) e é exatamente a granularidade da tabela de fatos da Parte 3. **Custo:** consultar "vínculos de um curso" exige varrer o array (mitigado pelo índice `vinculos.curso`).

## 4. Como as restrições são garantidas

| Restrição SQL | No MongoDB | Onde |
|---|---|---|
| Chave primária | `_id` único + índice unique para chaves compostas | automático / `schema.py` |
| UNIQUE (login, cpf, uq_curso, uq_turma) | índices unique; **parciais** (`$type`) para tratar NULL como o PostgreSQL (vários NULL permitidos) | `schema.py` |
| NOT NULL | `required` no `$jsonSchema` + tipo sem `"null"` | `schema.py` |
| Domínio (matricula VARCHAR(7), CPF NUMERIC(13), tamanhos) | `bsonType`, `maxLength`, `minimum/maximum` | `schema.py` |
| ENUM | `enum` | `schema.py` |
| CHECK (orcamento > 0, 1 ≤ creditos < 12) | `minimum` + `exclusiveMinimum`, `minimum/maximum` | `schema.py` |
| SERIAL / SEQUENCE | coleção `counters` com `$inc` atômico | `mongo_db.next_seq` |
| **Integridade referencial (FK)** | **não existe no MongoDB** → verificada **na aplicação** antes de gravar | `repositories.py` |
| ON DELETE SET NULL / CASCADE | emulado: `update_many` com `$unset`, `arrayFilters` ou `$pull` | `repositories.py` |

