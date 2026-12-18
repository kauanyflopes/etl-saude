-- Views prontas para análise.
CREATE OR REPLACE VIEW saude.vw_atendimentos_mensais AS
SELECT date_trunc('month', a.data_atendimento)::date AS mes,
       p.uf,
       a.tipo,
       COUNT(*)            AS atendimentos,
       SUM(a.custo)        AS custo_total,
       ROUND(AVG(a.custo), 2) AS custo_medio
FROM saude.fato_atendimento a
JOIN saude.dim_paciente p USING (id_paciente)
GROUP BY 1, 2, 3;

CREATE OR REPLACE VIEW saude.vw_exames_fora_referencia AS
SELECT tipo_exame,
       COUNT(*)                                            AS total,
       COUNT(*) FILTER (WHERE fora_referencia)             AS fora_referencia,
       ROUND(100.0 * COUNT(*) FILTER (WHERE fora_referencia) / COUNT(*), 1) AS pct_fora
FROM saude.fato_exame
GROUP BY tipo_exame;

CREATE OR REPLACE VIEW saude.vw_perfil_paciente AS
SELECT p.id_paciente, p.sexo, p.municipio, p.uf,
       DATE_PART('year', AGE(CURRENT_DATE, p.data_nascimento))::int AS idade,
       CASE
         WHEN p.data_nascimento IS NULL THEN 'desconhecida'
         WHEN AGE(CURRENT_DATE, p.data_nascimento) < INTERVAL '18 years' THEN '0-17'
         WHEN AGE(CURRENT_DATE, p.data_nascimento) < INTERVAL '40 years' THEN '18-39'
         WHEN AGE(CURRENT_DATE, p.data_nascimento) < INTERVAL '60 years' THEN '40-59'
         ELSE '60+'
       END AS faixa_etaria,
       COUNT(a.id_atendimento) AS atendimentos,
       COALESCE(SUM(a.custo), 0) AS custo_total
FROM saude.dim_paciente p
LEFT JOIN saude.fato_atendimento a USING (id_paciente)
GROUP BY p.id_paciente;
