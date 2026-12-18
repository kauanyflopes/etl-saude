"""Orquestra o ETL: python src/pipeline.py [--gerar-dados]"""
import argparse
import logging

from config import RAW_DIR
from extract import ARQUIVOS, extrair
from generate_data import gerar
from load import carregar
from transform import transformar

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pipeline")


def main() -> None:
    ap = argparse.ArgumentParser(description="Pipeline ETL de dados de saúde")
    ap.add_argument("--gerar-dados", action="store_true", help="(re)gera a base simulada antes de rodar")
    args = ap.parse_args()

    faltando = [a for a in ARQUIVOS if not (RAW_DIR / f"{a}.csv").exists()]
    if args.gerar_dados or faltando:
        log.info("Gerando dados simulados em %s", RAW_DIR)
        gerar()

    log.info("== EXTRAÇÃO ==")
    bruto = extrair()
    log.info("== TRANSFORMAÇÃO ==")
    tabelas, qualidade = transformar(bruto)
    for k, v in qualidade.items():
        log.info("  %-48s %6d", k, v)
    log.info("== CARGA ==")
    carregar(tabelas, qualidade)
    log.info("Pipeline concluído com sucesso.")


if __name__ == "__main__":
    main()
