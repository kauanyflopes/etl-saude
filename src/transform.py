"""Transformação: limpeza, padronização e validação. Funções puras, fáceis de testar."""
import hashlib
import re

import numpy as np
import pandas as pd

from config import CPF_SALT

# Faixas de referência (adultos, valores típicos) e limites de plausibilidade fisiológica.
REFERENCIA = {
    "glicemia":         {"min": 70.0, "max": 99.0,  "unidade": "mg/dL", "plaus": (20, 800)},
    "colesterol_total": {"min": 0.0,  "max": 199.0, "unidade": "mg/dL", "plaus": (50, 600)},
    "hemoglobina":      {"min": 12.0, "max": 17.5,  "unidade": "g/dL",  "plaus": (3, 25)},
    "creatinina":       {"min": 0.6,  "max": 1.3,   "unidade": "mg/dL", "plaus": (0.1, 15)},
}
SEXO_MAP = {"m": "M", "masc": "M", "masculino": "M", "f": "F", "fem": "F", "feminino": "F", "i": "I"}
TIPO_MAP = {"consulta": "Consulta", "urgencia": "Urgência", "urgência": "Urgência", "retorno": "Retorno"}


# ---------- helpers ----------
def cpf_valido(cpf: str) -> bool:
    d = re.sub(r"\D", "", cpf or "")
    if len(d) != 11 or d == d[0] * 11:
        return False
    for n in (9, 10):
        soma = sum(int(d[i]) * (n + 1 - i) for i in range(n))
        dv = (soma * 10) % 11 % 10
        if dv != int(d[n]):
            return False
    return True


def hash_cpf(cpf: str) -> str | None:
    """SHA-256 com sal: permite deduplicar sem armazenar o CPF (LGPD)."""
    if not cpf_valido(cpf):
        return None
    digitos = re.sub(r"\D", "", cpf)
    return hashlib.sha256(f"{CPF_SALT}{digitos}".encode()).hexdigest()


def parse_data(s: pd.Series) -> pd.Series:
    """Aceita AAAA-MM-DD e DD/MM/AAAA; o que não casar vira NaT."""
    s = s.str.strip()
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    br = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    return iso.fillna(br)


def parse_moeda(s: pd.Series) -> pd.Series:
    """'R$ 1.234,56' -> 1234.56 ; '123.45' -> 123.45"""
    s = s.str.replace("R$", "", regex=False).str.strip()
    tem_virgula = s.str.contains(",", regex=False)
    s = s.where(~tem_virgula, s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(s, errors="coerce")


# ---------- tabelas ----------
def transformar_pacientes(df: pd.DataFrame, q: dict) -> tuple[pd.DataFrame, dict]:
    """Retorna a dimensão e um mapa {id_duplicado: id_mantido}."""
    df = df.copy()
    q["pacientes_brutos"] = len(df)
    df["id_paciente"] = pd.to_numeric(df["id_paciente"], errors="coerce").astype("Int64")
    df["cpf_hash"] = df["cpf"].map(hash_cpf)
    q["cpf_invalido_ou_ausente"] = int(df["cpf_hash"].isna().sum())
    df["sexo"] = df["sexo"].str.strip().str.lower().map(SEXO_MAP).fillna("I")
    df["data_nascimento"] = parse_data(df["data_nascimento"])
    hoje = pd.Timestamp.today().normalize()
    invalida = df["data_nascimento"].isna() | (df["data_nascimento"] > hoje) | (df["data_nascimento"] < "1900-01-01")
    q["data_nascimento_invalida"] = int(invalida.sum())
    df.loc[invalida, "data_nascimento"] = pd.NaT
    df["municipio"] = df["municipio"].str.strip().str.title()
    df["uf"] = df["uf"].str.strip().str.upper()
    # duplicatas: mesmo CPF válido = mesma pessoa; mantém o menor id
    df = df.sort_values("id_paciente")
    dup = df["cpf_hash"].notna() & df.duplicated("cpf_hash", keep="first")
    q["pacientes_duplicados_removidos"] = int(dup.sum())
    mantido = df[~dup].set_index("cpf_hash")["id_paciente"]
    mapa = {int(r.id_paciente): int(mantido[r.cpf_hash]) for r in df[dup].itertuples()}
    df = df[~dup]
    q["pacientes_finais"] = len(df)
    cols = ["id_paciente", "cpf_hash", "sexo", "data_nascimento", "municipio", "uf"]
    return df[cols].reset_index(drop=True), mapa


def transformar_atendimentos(df: pd.DataFrame, ids_validos: set, mapa_dup: dict, q: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df.copy()
    q["atendimentos_brutos"] = len(df)
    df["id_atendimento"] = pd.to_numeric(df["id_atendimento"], errors="coerce").astype("Int64")
    df["id_paciente"] = pd.to_numeric(df["id_paciente"], errors="coerce").astype("Int64")
    df["id_paciente"] = df["id_paciente"].map(lambda i: mapa_dup.get(i, i) if pd.notna(i) else i).astype("Int64")
    df["data_atendimento"] = parse_data(df["data_atendimento"])
    df["custo"] = parse_moeda(df["custo"]).round(2)
    df["tipo"] = df["tipo"].str.strip().str.lower().map(TIPO_MAP)
    df["cid10"] = df["cid10"].str.strip().str.upper()
    df["unidade"] = df["unidade"].str.strip()

    hoje = pd.Timestamp.today().normalize()
    motivos = pd.Series("", index=df.index)
    motivos[df["data_atendimento"].isna() | (df["data_atendimento"] > hoje)] = "data inválida/futura"
    motivos[(motivos == "") & ~df["id_paciente"].isin(ids_validos)] = "paciente inexistente"
    motivos[(motivos == "") & (df["custo"].isna() | (df["custo"] < 0))] = "custo inválido"
    rej = df[motivos != ""].assign(motivo=motivos[motivos != ""])
    for m, n in rej["motivo"].value_counts().items():
        q[f"atendimentos_rejeitados: {m}"] = int(n)
    ok = df[motivos == ""].drop_duplicates("id_atendimento")

    unidades = (ok[["unidade"]].drop_duplicates().sort_values("unidade").reset_index(drop=True))
    unidades["id_unidade"] = unidades.index + 1
    ok = ok.merge(unidades, on="unidade")
    q["atendimentos_finais"] = len(ok)
    cols = ["id_atendimento", "id_paciente", "id_unidade", "data_atendimento", "tipo", "cid10", "custo"]
    return ok[cols].reset_index(drop=True), unidades[["id_unidade", "unidade"]].rename(columns={"unidade": "nome"})


def transformar_exames(df: pd.DataFrame, ids_atend: set, q: dict) -> pd.DataFrame:
    df = df.copy()
    q["exames_brutos"] = len(df)
    df["id_exame"] = pd.to_numeric(df["id_exame"], errors="coerce").astype("Int64")
    df["id_atendimento"] = pd.to_numeric(df["id_atendimento"], errors="coerce").astype("Int64")
    df["tipo_exame"] = df["tipo_exame"].str.strip().str.lower()
    df["resultado"] = pd.to_numeric(df["resultado"].str.replace(",", ".", regex=False), errors="coerce")

    def plausivel(r):
        ref = REFERENCIA.get(r["tipo_exame"])
        return bool(ref) and pd.notna(r["resultado"]) and ref["plaus"][0] <= r["resultado"] <= ref["plaus"][1]

    ok_plaus = df.apply(plausivel, axis=1)
    q["exames_rejeitados: valor implausível"] = int((~ok_plaus).sum())
    df = df[ok_plaus]
    sem_atend = ~df["id_atendimento"].isin(ids_atend)
    q["exames_rejeitados: atendimento inexistente"] = int(sem_atend.sum())
    df = df[~sem_atend].drop_duplicates("id_exame")
    df["unidade_medida"] = df["tipo_exame"].map(lambda t: REFERENCIA[t]["unidade"])
    df["fora_referencia"] = df.apply(
        lambda r: not (REFERENCIA[r["tipo_exame"]]["min"] <= r["resultado"] <= REFERENCIA[r["tipo_exame"]]["max"]), axis=1)
    q["exames_finais"] = len(df)
    return df[["id_exame", "id_atendimento", "tipo_exame", "resultado", "unidade_medida", "fora_referencia"]].reset_index(drop=True)


def transformar(raw: dict[str, pd.DataFrame]) -> tuple[dict[str, pd.DataFrame], dict]:
    q: dict = {}
    pac, mapa = transformar_pacientes(raw["pacientes"], q)
    # atendimentos de cadastros duplicados são reapontados para o paciente mantido
    atend, unid = transformar_atendimentos(raw["atendimentos"], set(pac["id_paciente"]), mapa, q)
    exa = transformar_exames(raw["exames"], set(atend["id_atendimento"]), q)
    return {"dim_paciente": pac, "dim_unidade": unid, "fato_atendimento": atend, "fato_exame": exa}, q
