"""Extração: lê os CSVs brutos como texto (nada é convertido ainda)."""
import logging

import pandas as pd

from config import RAW_DIR

log = logging.getLogger(__name__)
ARQUIVOS = ("pacientes", "atendimentos", "exames")


def extrair() -> dict[str, pd.DataFrame]:
    dfs = {}
    for nome in ARQUIVOS:
        caminho = RAW_DIR / f"{nome}.csv"
        dfs[nome] = pd.read_csv(caminho, dtype=str, keep_default_na=False)
        log.info("Extraído %-13s %6d linhas", nome, len(dfs[nome]))
    return dfs
