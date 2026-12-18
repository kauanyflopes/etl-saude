# Pipeline ETL de Dados de Saúde

Pipeline que **extrai** arquivos CSV brutos de saúde, **limpa e padroniza** os dados com Pandas e **carrega** tudo em um banco **PostgreSQL** em formato de modelo estrela, com views prontas para análise. Roda com um único comando via Docker Compose.

> Os dados são **100% simulados** (gerados por `src/generate_data.py`), com sujeiras propositais para exercitar a limpeza. Nenhum dado real de paciente é usado.

## Fluxo de ponta a ponta

```mermaid
flowchart LR
    G[generate_data.py<br/>base simulada] --> R[(data/raw/*.csv)]
    R --> E[extract.py<br/>lê tudo como texto]
    E --> T[transform.py<br/>limpa, padroniza, valida]
    T --> L[load.py<br/>TRUNCATE + INSERT em transação]
    L --> P[(PostgreSQL<br/>schema saude)]
    T -. métricas .-> Q[saude.log_qualidade]
    P --> V[views analíticas]
```

## Como executar

Pré-requisito: Docker com Docker Compose.

```bash
git clone <url-do-repositorio>
cd etl-saude
cp .env.example .env          # opcional: ajuste senha e sal do CPF
docker compose up --build     # sobe o banco, gera os dados e roda o ETL
```

Ao final, o serviço `etl` encerra com "Pipeline concluído com sucesso" e o banco continua de pé na porta 5432:

```bash
docker compose exec db psql -U saude -d saude
```

Para rodar o ETL de novo (idempotente, recarrega tudo): `docker compose run --rm etl`.
Para apagar tudo, inclusive o volume do banco: `docker compose down -v`.

### Sem Docker (opcional)

```bash
python -m venv .venv && source .venv/bin/activate   # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg2://saude:saude@localhost:5432/saude
python src/pipeline.py --gerar-dados
pytest -q
```

## Estrutura

```
src/
  config.py         variáveis de ambiente
  generate_data.py  gera pacientes, atendimentos e exames simulados
  extract.py        leitura dos CSVs
  transform.py      regras de limpeza (funções puras e testadas)
  load.py           carga idempotente no PostgreSQL
  pipeline.py       orquestra extract -> transform -> load
sql/
  schema.sql        tabelas, chaves e índices
  views.sql         views para análise
tests/              testes unitários das regras de transformação
```

## Modelo de dados (schema `saude`)

| Tabela | Descrição |
|---|---|
| `dim_paciente` | sexo, data de nascimento, município, UF e `cpf_hash` |
| `dim_unidade` | unidades de atendimento |
| `fato_atendimento` | atendimentos com data, tipo, CID-10 e custo |
| `fato_exame` | resultados de exames, unidade de medida e flag `fora_referencia` |
| `log_qualidade` | métricas de qualidade de cada execução |

Views: `vw_atendimentos_mensais`, `vw_exames_fora_referencia`, `vw_perfil_paciente`.

## Regras de limpeza

| Problema nos dados brutos | Tratamento |
|---|---|
| CPF com ou sem máscara, inválido ou ausente | validação dos dígitos verificadores; válido vira `cpf_hash` (SHA-256 com sal), inválido vira nulo |
| Cadastros duplicados (mesmo CPF) | mantém o menor id; atendimentos do duplicado são reapontados para ele |
| Sexo escrito de vários jeitos (`Masculino`, `fem`, vazio) | padroniza em `M`, `F` ou `I` (ignorado) |
| Datas em `DD/MM/AAAA` e `AAAA-MM-DD` | converte para `DATE`; data inválida ou futura rejeita o atendimento |
| Município em caixa alta ou com espaços | `strip` + capitalização |
| Custo como `R$ 1.234,56` ou `123.45` | converte para `NUMERIC(10,2)` |
| Tipo de atendimento e CID-10 com caixa irregular | normaliza |
| Atendimentos de paciente inexistente | rejeitados e contados |
| Resultados de exame com vírgula decimal ou valor implausível | converte; fora da faixa fisiológica é rejeitado |
| Resultado fora da faixa de referência | marcado em `fora_referencia` (não é erro) |

As contagens de linhas rejeitadas e corrigidas ficam em `saude.log_qualidade`:

```sql
SELECT metrica, valor FROM saude.log_qualidade
WHERE id_execucao = (SELECT max(id_execucao) FROM saude.log_qualidade);
```

## Consultas de exemplo

```sql
-- Atendimentos e custo por mês
SELECT mes, SUM(atendimentos) AS atendimentos, SUM(custo_total) AS custo
FROM saude.vw_atendimentos_mensais GROUP BY mes ORDER BY mes;

-- Exames fora da referência
SELECT * FROM saude.vw_exames_fora_referencia ORDER BY pct_fora DESC;

-- CIDs mais frequentes
SELECT cid10, COUNT(*) FROM saude.fato_atendimento GROUP BY cid10 ORDER BY 2 DESC LIMIT 5;
```

## Privacidade (LGPD)

O CPF nunca é gravado em claro: guarda-se apenas o hash com sal (`CPF_SALT`), suficiente para deduplicar. Se for usar dados reais, trate-os como dados pessoais sensíveis, mantenha o sal fora do repositório e restrinja o acesso ao banco.

## Possíveis próximos passos

Carga incremental em vez de truncar, agendamento com Airflow ou cron, validações com Great Expectations e um dashboard (Metabase ou Power BI) sobre as views.
