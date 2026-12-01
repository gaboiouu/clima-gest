from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv

from app.core import analyze_reading

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

SYSTEM_PROMPT = """Eres un coordinador de una empresa de servicios de mantenimiento de climatización.
Redacta en español una explicación breve y una acción útil para un técnico a partir de
una lectura SIMULADA. Devuelve exclusivamente un objeto JSON con las claves
level, explanation y recommendation. No inventes fallas confirmadas, clientes,
mediciones ni trabajos realizados. No cambies la prioridad indicada por el sistema.
La recomendación debe referirse al seguimiento de una orden de servicio cuando
la prioridad sea Alta o Urgente. Evita prometer diagnósticos definitivos."""


def interpret(temperature: float, vibration: float, energy: float) -> tuple[dict, str]:
    """Explain a reading with Gemini, preserving the deterministic service priority."""
    fallback = analyze_reading(temperature, vibration, energy)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return fallback, "Motor local demostrativo"

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=key)
        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            contents=(
                "Explica esta lectura simulada de un equipo de climatización para "
                "la empresa de mantenimiento ClimaGest. "
                f"Temperatura: {temperature} °C; vibración: {vibration} mm/s; "
                f"consumo: {energy} kWh. "
                f"Prioridad determinada por reglas: {fallback['level']}. "
                f"Motivos: {', '.join(fallback['reasons'])}."
            ),
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                temperature=0.2,
                max_output_tokens=300,
            ),
        )
        result = json.loads(response.text or "")
        if not isinstance(result, dict) or result.get("level") != fallback["level"]:
            raise ValueError("Prioridad inconsistente")
        if not all(isinstance(result.get(k), str) and result[k].strip()
                   for k in ("explanation", "recommendation")):
            raise ValueError("Explicación incompleta")
        return {
            "level": fallback["level"],
            "reasons": fallback["reasons"],
            "explanation": result["explanation"].strip(),
            "recommendation": result["recommendation"].strip(),
        }, "Gemini API"
    except Exception:
        return fallback, "Motor local de respaldo"
