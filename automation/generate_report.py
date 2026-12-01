from pathlib import Path

from app.core import export_summary_json, export_tickets_csv, list_readings, list_tickets, seed_demo

DB = Path("data/climagest.db")
seed_demo(DB)
readings, tickets = list_readings(DB), list_tickets(DB)
csv_path = export_tickets_csv(tickets, "data/ordenes_servicio.csv")
json_path = export_summary_json(readings, tickets, "data/resumen_servicio.json")
print(f"Reportes generados: {len(readings)} lecturas, {len(tickets)} órdenes, {csv_path}, {json_path}")
