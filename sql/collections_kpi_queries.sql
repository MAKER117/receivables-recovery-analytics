-- ============================================================================
-- Receivables Recovery Analytics — PostgreSQL / BigQuery Window Function Queries
-- ============================================================================

-- 1. Aging exposure & cumulative share using SUM() OVER ()
SELECT
  bucket_mora,
  COUNT(*) AS cuentas,
  ROUND(SUM(saldo_actual_usd), 2) AS saldo_actual_usd,
  ROUND(
    100.0 * SUM(saldo_actual_usd) / NULLIF(SUM(SUM(saldo_actual_usd)) OVER (), 0), 2
  ) AS pct_exposicion,
  ROUND(
    100.0 * SUM(monto_recuperado_usd) / NULLIF(SUM(saldo_inicial_usd), 0), 2
  ) AS tasa_recuperacion_pct
FROM public.cartera_cuentas
GROUP BY bucket_mora
ORDER BY saldo_actual_usd DESC;

-- 2. Top 20 highest-expected-value accounts per segment using RANK()
WITH ranked AS (
  SELECT
    cuenta_id,
    segmento,
    dias_mora,
    saldo_actual_usd,
    score_propension,
    ROUND(saldo_actual_usd * (score_propension / 100.0), 2) AS valor_esperado_usd,
    RANK() OVER (
      PARTITION BY segmento
      ORDER BY saldo_actual_usd * (score_propension / 100.0) DESC
    ) AS ranking_segmento
  FROM public.cartera_cuentas
  WHERE saldo_actual_usd > 0
)
SELECT *
FROM ranked
WHERE ranking_segmento <= 20
ORDER BY segmento, ranking_segmento;

-- 3. Month-over-Month Cohort Recovery Delta using LAG()
WITH cohortes AS (
  SELECT
    cohorte,
    SUM(monto_recuperado_usd) / NULLIF(SUM(saldo_inicial_usd), 0) AS tasa_rec
  FROM public.cartera_cuentas
  GROUP BY cohorte
)
SELECT
  cohorte,
  ROUND(tasa_rec * 100, 2) AS tasa_recuperacion_pct,
  ROUND(LAG(tasa_rec) OVER (ORDER BY cohorte) * 100, 2) AS tasa_mes_anterior_pct,
  ROUND((tasa_rec - LAG(tasa_rec) OVER (ORDER BY cohorte)) * 100, 2) AS delta_pp
FROM cohortes
ORDER BY cohorte;
