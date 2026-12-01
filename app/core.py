from __future__ import annotations

import csv
import json
import random
import sqlite3
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

CLIENTS = [
    ("Panadería Norte", "AC-101"),
    ("Farmacia Centro", "AC-202"),
    ("Tienda Sur", "AC-303"),
]
STATUSES = ("Pendiente", "En atención", "Resuelto")
LEVELS = ("Normal", "Media", "Alta", "Urgente")


def priority_level(temperature: float, vibration: float, energy: float) -> tuple[str, list[str]]:
    score = 0
    reasons: list[str] = []
    if temperature >= 35:
        score += 2
        reasons.append("temperatura de operación muy elevada")
    elif temperature >= 30:
        score += 1
        reasons.append("temperatura de operación elevada")
    if vibration >= 8:
        score += 2
        reasons.append("vibración intensa")
    elif vibration >= 5:
        score += 1
        reasons.append("vibración superior al rango de demostración")
    if energy >= 14:
        score += 2
        reasons.append("consumo energético muy elevado")
    elif energy >= 10:
        score += 1
        reasons.append("consumo energético elevado")
    level = "Urgente" if score >= 4 else "Alta" if score >= 2 else "Media" if score == 1 else "Normal"
    return level, reasons or ["valores dentro del rango de demostración"]


def recommendation(level: str) -> str:
    return {
        "Urgente": "Asignar un técnico con prioridad y verificar el equipo antes de continuar su uso.",
        "Alta": "Crear una orden de servicio y programar una revisión técnica próxima.",
        "Media": "Observar la siguiente lectura y planificar mantenimiento preventivo.",
        "Normal": "Mantener el monitoreo y el mantenimiento periódico.",
    }[level]


def analyze_reading(temperature: float, vibration: float, energy: float) -> dict:
    level, reasons = priority_level(temperature, vibration, energy)
    return {
        "level": level,
        "reasons": reasons,
        "explanation": f"Prioridad {level.lower()} por " + ", ".join(reasons) + ".",
        "recommendation": recommendation(level),
    }


def connect(path: str | Path) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS readings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        recorded_at TEXT NOT NULL,
        client TEXT NOT NULL,
        equipment TEXT NOT NULL,
        temperature REAL NOT NULL,
        vibration REAL NOT NULL,
        energy REAL NOT NULL,
        priority TEXT NOT NULL,
        explanation TEXT NOT NULL,
        recommendation TEXT NOT NULL
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reading_id INTEGER NOT NULL UNIQUE,
        created_at TEXT NOT NULL,
        client TEXT NOT NULL,
        equipment TEXT NOT NULL,
        priority TEXT NOT NULL,
        status TEXT NOT NULL,
        summary TEXT NOT NULL,
        recommendation TEXT NOT NULL,
        FOREIGN KEY (reading_id) REFERENCES readings(id)
    )""")
    con.commit()
    return con


def add_reading(
    path: str | Path,
    client: str,
    equipment: str,
    temperature: float,
    vibration: float,
    energy: float,
    recorded_at: str | None = None,
    analysis: dict | None = None,
) -> tuple[int, int | None]:
    if client not in [name for name, _ in CLIENTS] or (client, equipment) not in CLIENTS:
        raise ValueError("Cliente o equipo no reconocido")
    if not (-10 <= temperature <= 60 and 0 <= vibration <= 20 and 0 <= energy <= 30):
        raise ValueError("Lectura fuera del rango permitido")
    result = analyze_reading(temperature, vibration, energy)
    if analysis is not None:
        if analysis.get("level") != result["level"]:
            raise ValueError("La interpretación no coincide con la prioridad calculada")
        result["explanation"] = analysis["explanation"]
        result["recommendation"] = analysis["recommendation"]
    stamp = recorded_at or datetime.now().isoformat(timespec="seconds")
    con = connect(path)
    try:
        cur = con.execute(
            """INSERT INTO readings
            (recorded_at,client,equipment,temperature,vibration,energy,priority,explanation,recommendation)
            VALUES (?,?,?,?,?,?,?,?,?)""",
            (stamp, client, equipment, temperature, vibration, energy,
             result["level"], result["explanation"], result["recommendation"]),
        )
        reading_id = int(cur.lastrowid)
        ticket_id = None
        if result["level"] in ("Alta", "Urgente"):
            ticket = con.execute(
                """INSERT INTO tickets
                (reading_id,created_at,client,equipment,priority,status,summary,recommendation)
                VALUES (?,?,?,?,?,?,?,?)""",
                (reading_id, stamp, client, equipment, result["level"], "Pendiente",
                 result["explanation"], result["recommendation"]),
            )
            ticket_id = int(ticket.lastrowid)
        con.commit()
        return reading_id, ticket_id
    finally:
        con.close()


def list_readings(path: str | Path, limit: int | None = None) -> list[dict]:
    con = connect(path)
    try:
        query = "SELECT * FROM readings ORDER BY recorded_at DESC, id DESC"
        params = () if limit is None else (limit,)
        if limit is not None:
            query += " LIMIT ?"
        return [dict(row) for row in con.execute(query, params)]
    finally:
        con.close()


def list_tickets(path: str | Path) -> list[dict]:
    con = connect(path)
    try:
        return [dict(row) for row in con.execute(
            """SELECT * FROM tickets ORDER BY
            CASE status WHEN 'Pendiente' THEN 0 WHEN 'En atención' THEN 1 ELSE 2 END,
            CASE priority WHEN 'Urgente' THEN 0 ELSE 1 END, created_at DESC"""
        )]
    finally:
        con.close()


def update_ticket_status(path: str | Path, ticket_id: int, status: str) -> bool:
    if status not in STATUSES:
        raise ValueError("Estado no permitido")
    con = connect(path)
    try:
        cur = con.execute("UPDATE tickets SET status=? WHERE id=?", (status, ticket_id))
        con.commit()
        return cur.rowcount == 1
    finally:
        con.close()


def seed_demo(path: str | Path, seed: int = 96) -> None:
    if list_readings(path, 1):
        return
    rng = random.Random(seed)
    start = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=23)
    for hour in range(24):
        for index, (client, equipment) in enumerate(CLIENTS):
            midday = max(0, 1 - abs(hour - 14) / 10)
            temperature = round(24 + 5 * midday + index * 0.7 + rng.uniform(-1.4, 1.7), 1)
            vibration = round(3.3 + index * 0.65 + rng.uniform(-0.7, 1.5), 1)
            energy = round(8.6 + midday * 2 + index * 0.6 + rng.uniform(-0.9, 1.4), 1)
            if hour in (13, 14) and index == 2:
                temperature = round(temperature + 8, 1)
                vibration = round(vibration + 5, 1)
                energy = round(energy + 6, 1)
            add_reading(path, client, equipment, temperature, max(0, vibration),
                        max(0, energy), (start + timedelta(hours=hour)).isoformat(timespec="seconds"))


def metrics(readings: list[dict], tickets: list[dict]) -> dict:
    priorities = Counter(row["priority"] for row in readings)
    statuses = Counter(row["status"] for row in tickets)
    return {
        "readings": len(readings),
        "tickets": len(tickets),
        "pending": statuses["Pendiente"],
        "urgent": Counter(row["priority"] for row in tickets)["Urgente"],
        "average_temperature": round(sum(row["temperature"] for row in readings) / len(readings), 1) if readings else 0,
        "priorities": dict(priorities),
        "statuses": dict(statuses),
    }


def export_tickets_csv(tickets: list[dict], output: str | Path) -> Path:
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = ["id", "created_at", "client", "equipment", "priority", "status", "summary", "recommendation"]
    with output.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(tickets)
    return output


def export_summary_json(readings: list[dict], tickets: list[dict], output: str | Path) -> Path:
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "metrics": metrics(readings, tickets),
        "tickets": tickets,
        "readings": readings,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return output
