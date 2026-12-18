"""Gera uma base SIMULADA de saúde (sem dados reais de pacientes) com sujeiras
propositais: CPFs mascarados/inválidos, datas em formatos mistos, sexo escrito de
vários jeitos, duplicatas, valores monetários em texto e decimais com vírgula."""
import random
from datetime import date, timedelta

import numpy as np
import pandas as pd

from config import RAW_DIR

MUNICIPIOS = [
    ("Dourados", "MS"), ("Campo Grande", "MS"), ("Ponta Porã", "MS"),
    ("Três Lagoas", "MS"), ("Corumbá", "MS"), ("Maracaju", "MS"),
]
UNIDADES = ["UBS Central", "UPA Dourados", "Hospital Municipal", "Clínica da Família", "UBS Jardim"]
CIDS = ["I10", "E11", "J45", "A09", "M54", "F32", "K29", "J06", "N39", "E78"]
EXAMES = ["glicemia", "colesterol_total", "hemoglobina", "creatinina"]


def _dv(digs: list[int], peso_ini: int) -> int:
    soma = sum(d * p for d, p in zip(digs, range(peso_ini, 1, -1)))
    resto = (soma * 10) % 11
    return 0 if resto == 10 else resto


def cpf_valido(rng: random.Random) -> str:
    base = [rng.randint(0, 9) for _ in range(9)]
    d1 = _dv(base, 10)
    d2 = _dv(base + [d1], 11)
    return "".join(map(str, base + [d1, d2]))


def mascara(cpf: str) -> str:
    return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"


def gerar(n_pacientes=2000, n_atend=6000, n_exames=8000, seed=42) -> None:
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # ---- pacientes
    linhas = []
    for pid in range(1, n_pacientes + 1):
        cpf = cpf_valido(rng)
        r = rng.random()
        if r < 0.03:
            cpf = cpf[:-1] + str((int(cpf[-1]) + 1) % 10)  # dígito verificador errado
        elif r < 0.05:
            cpf = ""  # ausente
        elif r < 0.65:
            cpf = mascara(cpf)
        nasc = date(1930, 1, 1) + timedelta(days=rng.randint(0, 33000))
        nasc_txt = nasc.strftime("%d/%m/%Y") if rng.random() < 0.5 else nasc.isoformat()
        mun, uf = rng.choice(MUNICIPIOS)
        mun = rng.choice([mun, mun.upper(), f"  {mun.lower()} "])
        sexo = rng.choice(["M", "F", "Masculino", "feminino", "fem", "masc", "", "I"])
        linhas.append((pid, cpf, sexo, nasc_txt, mun, uf))
    pac = pd.DataFrame(linhas, columns=["id_paciente", "cpf", "sexo", "data_nascimento", "municipio", "uf"])
    dup = pac.sample(frac=0.03, random_state=seed).copy()
    dup["id_paciente"] = range(n_pacientes + 1, n_pacientes + 1 + len(dup))  # mesmo CPF, outro id
    pd.concat([pac, dup]).sample(frac=1, random_state=seed).to_csv(RAW_DIR / "pacientes.csv", index=False)

    # ---- atendimentos
    linhas = []
    for aid in range(1, n_atend + 1):
        d = date(2024, 1, 1) + timedelta(days=rng.randint(0, 700))
        if rng.random() < 0.01:
            d = date.today() + timedelta(days=rng.randint(10, 400))  # data futura (inválida)
        data_txt = d.strftime("%d/%m/%Y") if rng.random() < 0.4 else d.isoformat()
        custo = round(float(nrng.gamma(2.0, 90.0)), 2)
        custo_txt = f"R$ {custo:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        if rng.random() < 0.5:
            custo_txt = str(custo)
        pid = rng.randint(1, n_pacientes) if rng.random() > 0.01 else n_pacientes + 5000  # órfão
        linhas.append((aid, pid, rng.choice(UNIDADES), data_txt,
                       rng.choice(["Consulta", "Urgência", "Retorno", "consulta", "URGENCIA"]),
                       rng.choice(CIDS).lower() if rng.random() < 0.3 else rng.choice(CIDS), custo_txt))
    pd.DataFrame(linhas, columns=["id_atendimento", "id_paciente", "unidade", "data_atendimento",
                                  "tipo", "cid10", "custo"]).to_csv(RAW_DIR / "atendimentos.csv", index=False)

    # ---- exames
    medias = {"glicemia": (95, 25), "colesterol_total": (190, 40), "hemoglobina": (14, 1.8), "creatinina": (0.95, 0.25)}
    linhas = []
    for eid in range(1, n_exames + 1):
        tipo = rng.choice(EXAMES)
        mu, sd = medias[tipo]
        val = round(float(nrng.normal(mu, sd)), 2)
        if rng.random() < 0.01:
            val = val * 100  # outlier absurdo
        txt = str(val).replace(".", ",") if rng.random() < 0.5 else str(val)
        linhas.append((eid, rng.randint(1, n_atend), tipo.upper() if rng.random() < 0.2 else tipo, txt))
    pd.DataFrame(linhas, columns=["id_exame", "id_atendimento", "tipo_exame", "resultado"]).to_csv(
        RAW_DIR / "exames.csv", index=False)
    print(f"Dados simulados gerados em {RAW_DIR}")


if __name__ == "__main__":
    gerar()
