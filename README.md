# receivables-recovery-analytics

Senior-level **Collections, Credit Risk & Portfolio Recovery Analytics** engine built with Python (zero external dependencies), SQLite, and PostgreSQL window-function queries.

> **Synthetic Data Only:** Models 3,000 anonymized accounts and ~8,500 contact/Promise-to-Pay (PTP) events in USD (`seed=117`). Zero confidential or real customer data.

## Workflow

```mermaid
flowchart LR
  A["Synthetic Portfolio (3,000 accounts)"] --> B["Python + SQLite Engine"]
  B --> C["Aging Buckets (0..+90d)"]
  B --> D["PTP Conversion by Channel"]
  B --> E["Propensity Scoring (0–100)"]
  E --> F["Prioritized Call List CSV + HTML Executive Report"]
```

## Quickstart & Tests

```bash
python3 src/analytics_engine.py --output-dir output
python3 -m unittest discover -s tests -v
```

---

## Resumen en Español
Convierte la experiencia operativa real en **gestión de cartera y cobranzas (>= 90% desempeño)** en un motor reproducible de analítica: buckets de mora, efectividad de promesas de pago (PTP) por canal, cohortes *vintage*, scoring determinista de priorización (0–100) y consultas SQL con *Window Functions*.
