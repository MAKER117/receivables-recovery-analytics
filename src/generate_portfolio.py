#!/usr/bin/env python3
"""
Synthetic Receivables Portfolio Generator (100% synthetic USD data — zero real PII).
Produces 3,000 accounts and ~8,500 outreach / Promise-to-Pay (PTP) events.
"""

from __future__ import annotations

import datetime as dt
import random
from typing import Any

SEGMENTOS = ["Salud Privada", "Consumo Masivo", "Educación Online", "Servicios B2B"]
CANALES = ["WhatsApp", "Llamada", "SMS"]
MESES_COHORTE = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]


def bucket_de_mora(dias_mora: int) -> str:
    if dias_mora <= 0:
        return "0_corriente"
    if dias_mora <= 30:
        return "1_30_dias"
    if dias_mora <= 60:
        return "31_60_dias"
    if dias_mora <= 90:
        return "61_90_dias"
    return "mas_90_dias"


def generate_synthetic_portfolio(
    num_accounts: int = 3000, seed: int = 117
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rng = random.Random(seed)
    accounts: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    event_id = 0

    for idx in range(1, num_accounts + 1):
        cuenta_id = f"ACC-{idx:05d}"
        segmento = rng.choices(SEGMENTOS, weights=[0.30, 0.35, 0.20, 0.15], k=1)[0]
        cohorte = rng.choice(MESES_COHORTE)
        dias_mora = rng.choices(
            [0, rng.randint(1, 30), rng.randint(31, 60), rng.randint(61, 90), rng.randint(91, 180)],
            weights=[0.20, 0.30, 0.22, 0.15, 0.13],
            k=1,
        )[0]

        base_saldo = {
            "Salud Privada": (120, 1400),
            "Consumo Masivo": (45, 420),
            "Educación Online": (95, 780),
            "Servicios B2B": (250, 2600),
        }[segmento]
        saldo_inicial = round(rng.uniform(*base_saldo), 2)
        pagos_previos = rng.randint(0, 6)
        canal_preferido = rng.choices(CANALES, weights=[0.48, 0.34, 0.18], k=1)[0]

        # Generate 2 to 4 outreach/contact events per account (~8,500-9,000 total)
        num_events = rng.choices([2, 3, 4], weights=[0.30, 0.50, 0.20], k=1)[0]
        monto_recuperado_total = 0.0
        ptp_totales = 0
        ptp_cumplidas = 0
        contactos_efectivos = 0
        base_date = dt.date(int(cohorte[:4]), int(cohorte[5:7]), 5)

        for step in range(num_events):
            event_id += 1
            canal = canal_preferido if rng.random() < 0.72 else rng.choice(CANALES)
            p_contacto = {"WhatsApp": 0.64, "Llamada": 0.42, "SMS": 0.28}[canal]
            # Higher mora lowers contactability
            p_contacto = max(0.10, p_contacto - (dias_mora / 450.0))
            contacto = rng.random() < p_contacto

            es_ptp = False
            ptp_cumplida = False
            monto_pago = 0.0

            if contacto:
                contactos_efectivos += 1
                p_ptp = {"WhatsApp": 0.46, "Llamada": 0.52, "SMS": 0.22}[canal]
                p_ptp = max(0.08, p_ptp - (dias_mora / 520.0) + min(0.12, pagos_previos * 0.02))
                es_ptp = rng.random() < p_ptp
                if es_ptp:
                    ptp_totales += 1
                    p_cumple = 0.74 if dias_mora <= 30 else (0.52 if dias_mora <= 60 else 0.28)
                    if canal == "WhatsApp":
                        p_cumple += 0.05
                    ptp_cumplida = rng.random() < min(0.92, p_cumple)
                    if ptp_cumplida:
                        ptp_cumplidas += 1
                        restante = max(0.0, saldo_inicial - monto_recuperado_total)
                        if restante > 0:
                            frac = rng.uniform(0.35, 1.0) if dias_mora <= 30 else rng.uniform(0.20, 0.75)
                            monto_pago = round(min(restante, restante * frac), 2)
                            monto_recuperado_total = round(monto_recuperado_total + monto_pago, 2)

            events.append({
                "event_id": event_id,
                "cuenta_id": cuenta_id,
                "fecha_gestion": (base_date + dt.timedelta(days=step * 4 + rng.randint(0, 3))).isoformat(),
                "canal": canal,
                "contacto_efectivo": int(contacto),
                "promesa_pago": int(es_ptp),
                "promesa_cumplida": int(ptp_cumplida),
                "monto_pago_usd": monto_pago,
            })

        saldo_actual = round(max(0.0, saldo_inicial - monto_recuperado_total), 2)
        accounts.append({
            "cuenta_id": cuenta_id,
            "segmento": segmento,
            "cohorte": cohorte,
            "dias_mora": dias_mora,
            "bucket_mora": bucket_de_mora(dias_mora),
            "canal_preferido": canal_preferido,
            "pagos_previos": pagos_previos,
            "saldo_inicial_usd": saldo_inicial,
            "monto_recuperado_usd": monto_recuperado_total,
            "saldo_actual_usd": saldo_actual,
            "contactos_efectivos": contactos_efectivos,
            "ptp_totales": ptp_totales,
            "ptp_cumplidas": ptp_cumplidas,
        })

    return accounts, events
