"""Configuração central, lida de variáveis de ambiente (veja .env.example)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = Path(os.getenv("RAW_DIR", BASE_DIR / "data" / "raw"))
SQL_DIR = BASE_DIR / "sql"

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg2://saude:saude@localhost:5432/saude"
)
# Sal usado no hash do CPF (o CPF original nunca é gravado no banco).
CPF_SALT = os.getenv("CPF_SALT", "troque-este-sal")
