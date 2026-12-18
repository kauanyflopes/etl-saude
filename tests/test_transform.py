import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from transform import (cpf_valido, hash_cpf, parse_data, parse_moeda,  # noqa: E402
                       transformar_atendimentos, transformar_exames, transformar_pacientes)


def test_cpf_valido():
    assert cpf_valido("529.982.247-25")
    assert cpf_valido("52998224725")
    assert not cpf_valido("529.982.247-26")
    assert not cpf_valido("111.111.111-11")
    assert not cpf_valido("")


def test_hash_cpf_ignora_mascara():
    assert hash_cpf("529.982.247-25") == hash_cpf("52998224725")
    assert hash_cpf("123") is None


def test_parse_data_formatos_mistos():
    r = parse_data(pd.Series(["2024-03-05", "05/03/2024", "lixo", ""]))
    assert r.iloc[0] == r.iloc[1] == pd.Timestamp("2024-03-05")
    assert r.iloc[2:].isna().all()


def test_parse_moeda():
    r = parse_moeda(pd.Series(["R$ 1.234,56", "123.45", "99,9", "abc"]))
    assert list(r.iloc[:3]) == [1234.56, 123.45, 99.9]
    assert pd.isna(r.iloc[3])


def _pac():
    return pd.DataFrame({
        "id_paciente": ["1", "2", "3"],
        "cpf": ["529.982.247-25", "52998224725", ""],
        "sexo": ["Masculino", "m", "???"],
        "data_nascimento": ["01/02/1990", "1990-02-01", "31/02/1990"],
        "municipio": ["  dourados ", "DOURADOS", "x"], "uf": ["ms", "MS", "ms"]})


def test_pacientes_dedup_e_padronizacao():
    q = {}
    df, mapa = transformar_pacientes(_pac(), q)
    assert len(df) == 2 and mapa == {2: 1}
    assert set(df["sexo"]) == {"M", "I"}
    assert df.loc[df.id_paciente == 1, "municipio"].iloc[0] == "Dourados"
    assert q["pacientes_duplicados_removidos"] == 1
    assert q["data_nascimento_invalida"] == 1


def test_atendimentos_reaponta_duplicado_e_rejeita_orfao():
    atend = pd.DataFrame({
        "id_atendimento": ["10", "11", "12"], "id_paciente": ["2", "1", "999"],
        "unidade": ["UBS A", "UBS A", "UBS B"], "data_atendimento": ["2024-01-10", "10/01/2024", "2024-01-10"],
        "tipo": ["consulta", "URGENCIA", "Retorno"], "cid10": ["i10", "E11", "J45"],
        "custo": ["R$ 100,50", "80.0", "10"]})
    q = {}
    ok, unid = transformar_atendimentos(atend, {1, 3}, {2: 1}, q)
    assert list(ok["id_atendimento"]) == [10, 11]
    assert set(ok["id_paciente"]) == {1}
    assert ok["cid10"].tolist() == ["I10", "E11"]
    assert q["atendimentos_rejeitados: paciente inexistente"] == 1
    assert len(unid) == 1


def test_exames_flag_e_outlier():
    ex = pd.DataFrame({"id_exame": ["1", "2", "3"], "id_atendimento": ["10"] * 3,
                       "tipo_exame": ["GLICEMIA", "glicemia", "glicemia"],
                       "resultado": ["85,5", "130", "9500"]})
    q = {}
    out = transformar_exames(ex, {10}, q)
    assert out["fora_referencia"].tolist() == [False, True]
    assert q["exames_rejeitados: valor implausível"] == 1
