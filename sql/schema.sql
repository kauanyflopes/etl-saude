-- Esquema analítico (modelo estrela simples). Idempotente.
CREATE SCHEMA IF NOT EXISTS saude;

CREATE TABLE IF NOT EXISTS saude.dim_paciente (
    id_paciente      INTEGER PRIMARY KEY,
    cpf_hash         CHAR(64) UNIQUE,                 -- CPF nunca é armazenado em claro
    sexo             CHAR(1) NOT NULL CHECK (sexo IN ('M','F','I')),
    data_nascimento  DATE,
    municipio        TEXT,
    uf               CHAR(2)
);

CREATE TABLE IF NOT EXISTS saude.dim_unidade (
    id_unidade  INTEGER PRIMARY KEY,
    nome        TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS saude.fato_atendimento (
    id_atendimento    INTEGER PRIMARY KEY,
    id_paciente       INTEGER NOT NULL REFERENCES saude.dim_paciente(id_paciente),
    id_unidade        INTEGER NOT NULL REFERENCES saude.dim_unidade(id_unidade),
    data_atendimento  DATE NOT NULL,
    tipo              TEXT,
    cid10             TEXT,
    custo             NUMERIC(10,2) NOT NULL CHECK (custo >= 0)
);

CREATE TABLE IF NOT EXISTS saude.fato_exame (
    id_exame         INTEGER PRIMARY KEY,
    id_atendimento   INTEGER NOT NULL REFERENCES saude.fato_atendimento(id_atendimento),
    tipo_exame       TEXT NOT NULL,
    resultado        NUMERIC(10,2) NOT NULL,
    unidade_medida   TEXT NOT NULL,
    fora_referencia  BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS saude.log_qualidade (
    id_execucao  TIMESTAMP NOT NULL,
    metrica      TEXT NOT NULL,
    valor        INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_atend_data     ON saude.fato_atendimento (data_atendimento);
CREATE INDEX IF NOT EXISTS ix_atend_paciente ON saude.fato_atendimento (id_paciente);
CREATE INDEX IF NOT EXISTS ix_exame_atend    ON saude.fato_exame (id_atendimento);
