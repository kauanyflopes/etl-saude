"""Carga: grava no PostgreSQL de forma idempotente (TRUNCATE + INSERT em uma transação)."""
import logging
from datetime import datetime

import pandas as pd
from sqlalchemy import create_engine, text

from config import DATABASE_URL, SQL_DIR

log = logging.getLogger(__name__)
# ordem respeita as chaves estrangeiras
ORDEM = ["dim_paciente", "dim_unidade", "fato_atendimento", "fato_exame"]


def get_engine(tentativas: int = 30, espera: float = 2.0):
    """Cria engine e espera o banco aceitar conexões (útil no Docker Compose)."""
    import time
    engine = create_engine(DATABASE_URL, future=True, connect_args={"options": "-c client_encoding=UTF8"})
    for i in range(1, tentativas + 1):
        try:
            with engine.connect() as c:
                c.execute(text("SELECT 1"))
            return engine
        except Exception as e:  # noqa: BLE001
            log.warning("Banco indisponível (%d/%d): %s", i, tentativas, str(e).splitlines()[0])
            time.sleep(espera)
    raise RuntimeError("Não foi possível conectar ao banco.")


def carregar(tabelas: dict[str, pd.DataFrame], qualidade: dict) -> None:
    engine = get_engine()
    with engine.begin() as conn:
        for arq in ("schema.sql", "views.sql"):
            conn.exec_driver_sql((SQL_DIR / arq).read_text(encoding="utf-8"))
        conn.exec_driver_sql(
            "TRUNCATE saude.fato_exame, saude.fato_atendimento, saude.dim_unidade, saude.dim_paciente")
        for nome in ORDEM:
            df = tabelas[nome].astype(object).where(tabelas[nome].notna(), None)
            df.to_sql(nome, conn, schema="saude", if_exists="append", index=False,
                      method="multi", chunksize=1000)
            log.info("Carregado saude.%-18s %6d linhas", nome, len(df))
        agora = datetime.now().replace(microsecond=0)
        log_df = pd.DataFrame({"id_execucao": agora, "metrica": list(qualidade), "valor": list(qualidade.values())})
        log_df.to_sql("log_qualidade", conn, schema="saude", if_exists="append", index=False)
