# receivables-recovery-analytics

[![CI](https://github.com/MAKER117/receivables-recovery-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/MAKER117/receivables-recovery-analytics/actions/workflows/ci.yml) ![License: MIT](https://img.shields.io/badge/License-MIT-0F6E56.svg)

Senior-level **Collections, Credit Risk & Portfolio Recovery Analytics** engine built with Python (zero external dependencies), SQLite, and PostgreSQL window-function queries.

> **Synthetic Data Only:** Models 3,000 anonymized accounts and 8,682 contact/Promise-to-Pay (PTP) events in USD (`seed=117`). Zero confidential or real customer data.

![Executive Summary Preview](docs/assets/dashboard_preview.svg)

## Verified Sample Output (`seed=117`)

| Aging Bucket | Accounts | Initial Balance (USD) | Recovered (USD) | Remaining (USD) | Recovery % |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `0_corriente` | 616 | $389,040 | $124,427 | $264,614 | 32.0% |
| `1_30_dias` | 870 | $510,218 | $135,075 | $375,143 | 26.5% |
| `31_60_dias` | 659 | $379,729 | $51,423 | $328,306 | 13.5% |
| `61_90_dias` | 463 | $290,208 | $13,581 | $276,627 | 4.7% |
| `mas_90_dias` | 392 | $231,073 | $4,719 | $226,355 | 2.0% |

| Channel | Outreach Events | Contact Rate | PTP Kept % | Recovered (USD) |
| :--- | ---: | ---: | ---: | ---: |
| WhatsApp | 3,739 | 54.4% | 66.3% | $212,306 |
| Llamada | 2,981 | 31.1% | 60.9% | $99,675 |
| SMS | 1,962 | 19.0% | 60.5% | $17,244 |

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
