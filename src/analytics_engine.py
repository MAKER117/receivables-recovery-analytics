#!/usr/bin/env python3
"""
Receivables Recovery Analytics Engine — Aging, PTP Conversion, Vintage Cohorts & Scoring.
Zero external dependencies (Python 3.10+ stdlib + sqlite3).
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import sqlite3
from pathlib import Path
from typing import Any

from generate_portfolio import generate_synthetic_portfolio


def calcular_score_propension(acc: dict[str, Any]) -> tuple[float, str]:
    """
    Deterministic recovery propensity score [0, 100] to maximize USD recovered per agent hour.
    """
    dias = int(acc["dias_mora"])
    mora_score = 40.0 if dias == 0 else (33.0 if dias <= 30 else (22.0 if dias <= 60 else (12.0 if dias <= 90 else 4.0)))
    historial_score = min(20.0, int(acc["pagos_previos"]) * 3.5)
    contacto_score = 20.0 if int(acc["contactos_efectivos"]) >= 2 else (12.0 if int(acc["contactos_efectivos"]) == 1 else 2.0)

    ptp_tot = int(acc["ptp_totales"])
    ptp_ok = int(acc["ptp_cumplidas"])
    if ptp_tot > 0:
        ptp_score = 20.0 * (ptp_ok / ptp_tot)
    else:
        ptp_score = 8.0 if dias <= 30 else 3.0

    score = round(max(0.0, min(100.0, mora_score + historial_score + contacto_score + ptp_score)), 1)
    if score >= 65:
        tier = "Alta — Cierre Inmediato"
    elif score >= 40:
        tier = "Media — Negociación Estructurada"
    else:
        tier = "Baja — Automatización SMS/WA"
    return score, tier


def run_analytics(output_dir: Path, num_accounts: int = 3000, seed: int = 117) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    accounts, events = generate_synthetic_portfolio(num_accounts=num_accounts, seed=seed)

    conn = sqlite3.connect(":memory:")
    conn.executescript("""
      CREATE TABLE accounts (
        cuenta_id TEXT PRIMARY KEY,
        segmento TEXT,
        cohorte TEXT,
        dias_mora INTEGER,
        bucket_mora TEXT,
        canal_preferido TEXT,
        pagos_previos INTEGER,
        saldo_inicial_usd REAL,
        monto_recuperado_usd REAL,
        saldo_actual_usd REAL,
        contactos_efectivos INTEGER,
        ptp_totales INTEGER,
        ptp_cumplidas INTEGER,
        score_propension REAL,
        prioridad TEXT,
        valor_esperado_usd REAL
      );
      CREATE TABLE events (
        event_id INTEGER PRIMARY KEY,
        cuenta_id TEXT,
        fecha_gestion TEXT,
        canal TEXT,
        contacto_efectivo INTEGER,
        promesa_pago INTEGER,
        promesa_cumplida INTEGER,
        monto_pago_usd REAL
      );
    """)

    scored_accounts: list[dict[str, Any]] = []
    for a in accounts:
        score, tier = calcular_score_propension(a)
        ev = round(a["saldo_actual_usd"] * (score / 100.0), 2)
        item = {**a, "score_propension": score, "prioridad": tier, "valor_esperado_usd": ev}
        scored_accounts.append(item)

    conn.executemany(
        "INSERT INTO accounts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                a["cuenta_id"], a["segmento"], a["cohorte"], a["dias_mora"], a["bucket_mora"],
                a["canal_preferido"], a["pagos_previos"], a["saldo_inicial_usd"], a["monto_recuperado_usd"],
                a["saldo_actual_usd"], a["contactos_efectivos"], a["ptp_totales"], a["ptp_cumplidas"],
                a["score_propension"], a["prioridad"], a["valor_esperado_usd"],
            )
            for a in scored_accounts
        ],
    )
    conn.executemany(
        "INSERT INTO events VALUES (?,?,?,?,?,?,?,?)",
        [
            (
                e["event_id"], e["cuenta_id"], e["fecha_gestion"], e["canal"],
                e["contacto_efectivo"], e["promesa_pago"], e["promesa_cumplida"], e["monto_pago_usd"],
            )
            for e in events
        ],
    )

    total_inicial = round(conn.execute("SELECT SUM(saldo_inicial_usd) FROM accounts").fetchone()[0], 2)
    total_recuperado = round(conn.execute("SELECT SUM(monto_recuperado_usd) FROM accounts").fetchone()[0], 2)
    total_actual = round(conn.execute("SELECT SUM(saldo_actual_usd) FROM accounts").fetchone()[0], 2)

    aging_rows = [
        dict(zip(
            ["bucket_mora", "cuentas", "saldo_inicial_usd", "recuperado_usd", "saldo_actual_usd", "tasa_recuperacion"],
            row,
        ))
        for row in conn.execute("""
          SELECT
            bucket_mora,
            COUNT(*),
            ROUND(SUM(saldo_inicial_usd), 2),
            ROUND(SUM(monto_recuperado_usd), 2),
            ROUND(SUM(saldo_actual_usd), 2),
            ROUND(SUM(monto_recuperado_usd) / NULLIF(SUM(saldo_inicial_usd), 0), 4)
          FROM accounts
          GROUP BY bucket_mora
          ORDER BY CASE bucket_mora
            WHEN '0_corriente' THEN 1
            WHEN '1_30_dias' THEN 2
            WHEN '31_60_dias' THEN 3
            WHEN '61_90_dias' THEN 4
            ELSE 5 END
        """).fetchall()
    ]

    ptp_by_channel = [
        dict(zip(
            ["canal", "gestiones", "contactos", "promesas", "cumplidas", "tasa_contacto", "tasa_cumplimiento_ptp", "recuperado_usd"],
            row,
        ))
        for row in conn.execute("""
          SELECT
            canal,
            COUNT(*),
            SUM(contacto_efectivo),
            SUM(promesa_pago),
            SUM(promesa_cumplida),
            ROUND(CAST(SUM(contacto_efectivo) AS REAL) / NULLIF(COUNT(*), 0), 4),
            ROUND(CAST(SUM(promesa_cumplida) AS REAL) / NULLIF(SUM(promesa_pago), 0), 4),
            ROUND(SUM(monto_pago_usd), 2) AS recuperado_usd
          FROM events
          GROUP BY canal
          ORDER BY recuperado_usd DESC
        """).fetchall()
    ]

    vintage_rows = [
        dict(zip(
            ["cohorte", "cuentas", "saldo_inicial_usd", "recuperado_usd", "tasa_recuperacion"],
            row,
        ))
        for row in conn.execute("""
          SELECT
            cohorte,
            COUNT(*),
            ROUND(SUM(saldo_inicial_usd), 2),
            ROUND(SUM(monto_recuperado_usd), 2),
            ROUND(SUM(monto_recuperado_usd) / NULLIF(SUM(saldo_inicial_usd), 0), 4)
          FROM accounts
          GROUP BY cohorte
          ORDER BY cohorte
        """).fetchall()
    ]

    priority_summary = [
        dict(zip(["prioridad", "cuentas", "saldo_actual_usd", "score_promedio"], row))
        for row in conn.execute("""
          SELECT prioridad, COUNT(*), ROUND(SUM(saldo_actual_usd), 2), ROUND(AVG(score_propension), 1) AS score_promedio
          FROM accounts
          GROUP BY prioridad
          ORDER BY score_promedio DESC
        """).fetchall()
    ]

    # Export prioritized call list CSV (sorted DESC by expected USD value)
    call_list = sorted(scored_accounts, key=lambda x: x["valor_esperado_usd"], reverse=True)
    csv_path = output_dir / "prioritized_call_list.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        cols = [
            "cuenta_id", "segmento", "cohorte", "bucket_mora", "dias_mora",
            "canal_preferido", "saldo_actual_usd", "score_propension",
            "valor_esperado_usd", "prioridad",
        ]
        writer = csv.DictWriter(fh, fieldnames=cols)
        writer.writeheader()
        for row in call_list:
            writer.writerow({k: row[k] for k in cols})

    summary: dict[str, Any] = {
        "accounts_count": len(accounts),
        "events_count": len(events),
        "saldo_inicial_total_usd": total_inicial,
        "monto_recuperado_total_usd": total_recuperado,
        "saldo_actual_total_usd": total_actual,
        "tasa_recuperacion_global": round(total_recuperado / total_inicial, 4) if total_inicial else 0.0,
        "aging_buckets": aging_rows,
        "ptp_by_channel": ptp_by_channel,
        "vintage_cohorts": vintage_rows,
        "priority_tiers": priority_summary,
    }
    (output_dir / "summary_metrics.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # Generate standalone executive HTML report
    aging_html = "".join(
        f"<tr><td>{html.escape(r['bucket_mora'])}</td><td>{r['cuentas']:,}</td>"
        f"<td>${r['saldo_actual_usd']:,.2f}</td><td>{r['tasa_recuperacion']*100:.1f}%</td></tr>"
        for r in aging_rows
    )
    ptp_html = "".join(
        f"<tr><td>{html.escape(r['canal'])}</td><td>{r['gestiones']:,}</td>"
        f"<td>{r['tasa_contacto']*100:.1f}%</td><td>{r['tasa_cumplimiento_ptp']*100:.1f}%</td>"
        f"<td>${r['recuperado_usd']:,.2f}</td></tr>"
        for r in ptp_by_channel
    )
    report_html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Executive Receivables Recovery Report</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 2rem auto; max-width: 960px; padding: 0 1rem; color: #141A1D; background: #F7F6F2; }}
    h1 {{ margin-bottom: 0.25rem; }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1rem; margin: 1.5rem 0; }}
    .kpi {{ background: #FFFFFF; border: 1px solid #DFDBD0; border-radius: 10px; padding: 1rem; }}
    .kpi small {{ color: #4E5960; display: block; }}
    .kpi strong {{ font-size: 1.45rem; color: #0F6E56; }}
    table {{ width: 100%; border-collapse: collapse; background: #FFFFFF; margin: 1rem 0 2rem; border: 1px solid #DFDBD0; }}
    th, td {{ padding: 0.65rem 0.85rem; text-align: left; border-bottom: 1px solid #EFECE5; }}
    th {{ background: #111618; color: #FFFFFF; font-size: 0.88rem; }}
  </style>
</head>
<body>
  <h1>Receivables Recovery Analytics — Executive Summary</h1>
  <p>100% synthetic dataset · {summary['accounts_count']:,} accounts · {summary['events_count']:,} outreach / PTP events</p>
  <div class="kpi-grid">
    <div class="kpi"><small>Initial Balance</small><strong>${total_inicial:,.0f}</strong></div>
    <div class="kpi"><small>Recovered USD</small><strong>${total_recuperado:,.0f}</strong></div>
    <div class="kpi"><small>Remaining Balance</small><strong>${total_actual:,.0f}</strong></div>
    <div class="kpi"><small>Global Recovery Rate</small><strong>{summary['tasa_recuperacion_global']*100:.1f}%</strong></div>
  </div>
  <h2>Aging Buckets</h2>
  <table><thead><tr><th>Bucket</th><th>Accounts</th><th>Remaining USD</th><th>Recovery %</th></tr></thead><tbody>{aging_html}</tbody></table>
  <h2>Promise-to-Pay (PTP) Effectiveness by Channel</h2>
  <table><thead><tr><th>Channel</th><th>Touches</th><th>Contact %</th><th>PTP Kept %</th><th>Recovered USD</th></tr></thead><tbody>{ptp_html}</tbody></table>
</body>
</html>
"""
    (output_dir / "executive_recovery_report.html").write_text(report_html, encoding="utf-8")
    conn.close()
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Receivables Recovery Analytics Engine")
    parser.add_argument("--output-dir", default="output", help="Output folder")
    parser.add_argument("--accounts", type=int, default=3000, help="Number of synthetic accounts")
    parser.add_argument("--seed", type=int, default=117, help="RNG seed")
    args = parser.parse_args()

    res = run_analytics(Path(args.output_dir), num_accounts=args.accounts, seed=args.seed)
    print(
        f"OK: analyzed {res['accounts_count']} accounts & {res['events_count']} events | "
        f"recovered=${res['monto_recuperado_total_usd']:,.2f} ({res['tasa_recuperacion_global']*100:.1f}%)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
