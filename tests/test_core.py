import json
import pytest

from app.ai_service import interpret
from app.core import (
    add_reading, analyze_reading, export_summary_json, export_tickets_csv,
    list_readings, list_tickets, metrics, priority_level, seed_demo,
    update_ticket_status,
)


def test_normal_reading():
    assert priority_level(25, 2, 7)[0] == "Normal"


@pytest.mark.parametrize("values,expected", [
    ((29.9, 4.9, 9.9), "Normal"),
    ((30, 0, 0), "Media"),
    ((35, 0, 0), "Alta"),
    ((25, 5, 0), "Media"),
    ((25, 8, 0), "Alta"),
    ((25, 0, 10), "Media"),
    ((25, 0, 14), "Alta"),
    ((35, 8, 0), "Urgente"),
])
def test_priority_boundaries(values, expected):
    assert priority_level(*values)[0] == expected


def test_normal_and_medium_do_not_create_orders(tmp_path):
    db = tmp_path / "service.db"
    assert add_reading(db, "Tienda Sur", "AC-303", 25, 2, 7)[1] is None
    assert add_reading(db, "Tienda Sur", "AC-303", 30, 2, 7)[1] is None
    assert list_tickets(db) == []


def test_all_readings_are_returned_by_default(tmp_path):
    db = tmp_path / "service.db"
    for _ in range(501):
        add_reading(db, "Tienda Sur", "AC-303", 25, 2, 7)
    assert len(list_readings(db)) == 501
    assert len(list_readings(db, 1)) == 1


def test_urgent_reading():
    result = analyze_reading(38, 9, 17)
    assert result["level"] == "Urgente"
    assert "técnico" in result["recommendation"]


def test_seed_creates_reproducible_service_data(tmp_path):
    db = tmp_path / "demo.db"
    seed_demo(db)
    rows, tickets = list_readings(db), list_tickets(db)
    assert len(rows) == 72
    assert len(tickets) == 19
    assert metrics(rows, tickets)["urgent"] == 2
    seed_demo(db)
    assert len(list_readings(db)) == 72


def test_high_priority_creates_ticket(tmp_path):
    db = tmp_path / "service.db"
    reading_id, ticket_id = add_reading(db, "Tienda Sur", "AC-303", 34, 6, 12)
    assert reading_id == 1
    assert ticket_id == 1
    assert list_tickets(db)[0]["status"] == "Pendiente"


def test_ticket_status_is_updated(tmp_path):
    db = tmp_path / "service.db"
    add_reading(db, "Tienda Sur", "AC-303", 38, 9, 17)
    assert update_ticket_status(db, 1, "En atención")
    assert list_tickets(db)[0]["status"] == "En atención"


def test_local_interpretation_without_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    result, engine = interpret(38, 9, 17)
    assert result["level"] == "Urgente"
    assert engine == "Motor local demostrativo"


def test_gemini_explanation_preserves_rule_priority(monkeypatch):
    from types import SimpleNamespace
    from google import genai

    monkeypatch.setenv("GEMINI_API_KEY", "test-only-key")
    response = SimpleNamespace(text=json.dumps({
        "level": "Urgente",
        "explanation": "La lectura simulada requiere atención prioritaria.",
        "recommendation": "Abrir y atender la orden de servicio.",
    }))
    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **_: response))
    monkeypatch.setattr(genai, "Client", lambda **_: fake_client)
    result, engine = interpret(38, 9, 17)
    assert result["level"] == "Urgente"
    assert result["reasons"] == analyze_reading(38, 9, 17)["reasons"]
    assert result["explanation"] == "La lectura simulada requiere atención prioritaria."
    assert engine == "Gemini API"


def test_gemini_cannot_override_rule_priority(monkeypatch):
    from types import SimpleNamespace
    from google import genai

    monkeypatch.setenv("GEMINI_API_KEY", "test-only-key")
    response = SimpleNamespace(text=json.dumps({
        "level": "Normal", "explanation": "Sin urgencia.", "recommendation": "Esperar.",
    }))
    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **_: response))
    monkeypatch.setattr(genai, "Client", lambda **_: fake_client)
    result, engine = interpret(38, 9, 17)
    assert result["level"] == "Urgente"
    assert engine == "Motor local de respaldo"


def test_saved_explanation_matches_display(tmp_path):
    db = tmp_path / "service.db"
    result = analyze_reading(38, 9, 17)
    result["explanation"] = "Diagnóstico de prueba."
    add_reading(db, "Tienda Sur", "AC-303", 38, 9, 17, analysis=result)
    assert list_readings(db)[0]["explanation"] == result["explanation"]
    assert list_tickets(db)[0]["summary"] == result["explanation"]


def test_reports_contain_tickets_and_metrics(tmp_path):
    db = tmp_path / "service.db"
    add_reading(db, "Tienda Sur", "AC-303", 38, 9, 17)
    rows, tickets = list_readings(db), list_tickets(db)
    csv_path = export_tickets_csv(tickets, tmp_path / "orders.csv")
    json_path = export_summary_json(rows, tickets, tmp_path / "summary.json")
    assert "Tienda Sur" in csv_path.read_text(encoding="utf-8-sig")
    assert json.loads(json_path.read_text(encoding="utf-8"))["metrics"]["tickets"] == 1
