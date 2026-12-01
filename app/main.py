from __future__ import annotations

import html
import json
import os
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from app.ai_service import interpret
from app.core import (
    CLIENTS, STATUSES, add_reading, export_summary_json, export_tickets_csv,
    list_readings, list_tickets, metrics, seed_demo, update_ticket_status,
)

DB_PATH = Path(os.getenv("CLIMAGEST_DB", "data/climagest.db"))
CSV_PATH = Path("data/ordenes_servicio.csv")
JSON_PATH = Path("data/resumen_servicio.json")
STYLE_PATH = Path(__file__).with_name("style.css")

st.set_page_config(page_title="ClimaGest | Centro de servicio", page_icon="🔧", layout="wide", initial_sidebar_state="collapsed")
st.markdown(f"<style>{STYLE_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

if not st.session_state.get("entered_demo"):
    st.markdown('''<div class="welcome"><div class="welcome-mark"><i class="fi fi-rr-settings-sliders"></i> CLIMAGEST <span> / CENTRO DE SERVICIO</span></div><div class="welcome-grid"><div><div class="welcome-label"><span class="pulse"></span> MANTENIMIENTO INTELIGENTE</div><h1>Un mejor servicio<br>empieza aquí.</h1><p>Organiza las lecturas de tus equipos, identifica prioridades y da seguimiento a cada atención desde un solo lugar.</p><div class="welcome-features"><span><i class="fi fi-rr-pulse"></i> Monitoreo de equipos</span><span><i class="fi fi-rr-document"></i> Órdenes automáticas</span><span><i class="fi fi-rr-sparkles"></i> Análisis con IA</span></div></div><div class="welcome-panel"><div class="panel-label">TU CENTRO DE OPERACIONES</div><div class="panel-icon"><i class="fi fi-rr-wind"></i></div><h3>Todo bajo control</h3><p>Una vista clara de tus clientes, equipos y trabajos pendientes.</p><div class="panel-line"><span>Seguimiento de servicio</span><strong>Activo</strong></div><div class="panel-line"><span>Datos de ejemplo</span><strong>Disponibles</strong></div></div></div></div>''', unsafe_allow_html=True)
    left, right = st.columns([1, 2])
    with left:
        if st.button("Ingresar al centro de servicio →", type="primary", use_container_width=True):
            st.session_state["entered_demo"] = True
            st.rerun()
    st.caption("Acceso de demostración · Los clientes y las lecturas son simulados.")
    st.stop()

seed_demo(DB_PATH)
readings = list_readings(DB_PATH)
tickets = list_tickets(DB_PATH)
stats = metrics(readings, tickets)


def metric_card(label: str, value: str, foot: str, icon: str) -> str:
    return (
        '<div class="metric-card"><div class="metric-top">'
        f'<span>{html.escape(label)}</span><span class="metric-icon"><i class="fi fi-rr-{icon}" aria-hidden="true"></i></span>'
        f'</div><div class="metric-value">{html.escape(value)}</div><div class="metric-foot">{html.escape(foot)}</div></div>'
    )


st.markdown(
    '<div class="hero"><div class="hero-copy"><div class="eyebrow">Centro de servicio técnico · 2026</div>'
    '<h1>ClimaGest</h1><p>Mantenimiento de equipos de climatización para pequeños negocios.</p></div>'
    '<div class="hero-badge"><span class="pulse"></span>Operación demo · sensores simulados</div></div>',
    unsafe_allow_html=True,
)

dashboard, register, orders = st.tabs(["Panel de servicio", "Registrar diagnóstico", "Órdenes y reportes"])

with dashboard:
    st.markdown('<div class="section-head"><h2>Estado del servicio</h2><p>Lecturas de equipos y órdenes creadas automáticamente</p></div>', unsafe_allow_html=True)
    st.markdown('<div class="metrics">' + "".join([
        metric_card("Lecturas recibidas", str(stats["readings"]), "Tres equipos monitoreados", "pulse"),
        metric_card("Órdenes creadas", str(stats["tickets"]), "Prioridad alta o urgente", "document"),
        metric_card("Órdenes pendientes", str(stats["pending"]), "Por asignar o atender", "clock"),
        metric_card("Casos urgentes", str(stats["urgent"]), "Requieren atención prioritaria", "triangle-warning"),
    ]) + '</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-head"><h2>Telemetría y prioridades</h2><p>Datos de demostración de 24 horas</p></div>', unsafe_allow_html=True)
    left, right = st.columns([1.8, 1], gap="medium")
    with left:
        with st.container(border=True):
            st.markdown("### Temperatura por equipo")
            st.caption("Comparación de tres clientes · °C")
            frame = pd.DataFrame(readings).sort_values("recorded_at")
            frame["recorded_at"] = pd.to_datetime(frame["recorded_at"])
            line = alt.Chart(frame).mark_line(point=alt.OverlayMarkDef(size=20), strokeWidth=2.5).encode(
                x=alt.X("recorded_at:T", title=None, axis=alt.Axis(format="%H:%M", tickCount=6, labelAngle=0)),
                y=alt.Y("temperature:Q", title="°C", scale=alt.Scale(domain=[20, 42])),
                color=alt.Color("equipment:N", title=None, scale=alt.Scale(
                    domain=["AC-101", "AC-202", "AC-303"], range=["#126b73", "#dfa744", "#ce6650"])),
                tooltip=[alt.Tooltip("recorded_at:T", title="Hora", format="%d/%m %H:%M"),
                         alt.Tooltip("client:N", title="Cliente"),
                         alt.Tooltip("temperature:Q", title="Temperatura", format=".1f")],
            ).properties(height=285)
            st.altair_chart(line, use_container_width=True)
    with right:
        with st.container(border=True):
            st.markdown("### Clasificación de lecturas")
            st.caption("Prioridad de revisión técnica")
            order = ["Normal", "Media", "Alta", "Urgente"]
            levels = pd.DataFrame({"Nivel": order, "Cantidad": [stats["priorities"].get(x, 0) for x in order]})
            bars = alt.Chart(levels).mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5).encode(
                x=alt.X("Nivel:N", sort=order, title=None, axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Cantidad:Q", title=None, axis=alt.Axis(tickMinStep=1)),
                color=alt.Color("Nivel:N", legend=None, scale=alt.Scale(
                    domain=order, range=["#168173", "#dfa744", "#db7a3c", "#c4483d"])),
                tooltip=["Nivel:N", "Cantidad:Q"],
            ).properties(height=285)
            st.altair_chart(bars, use_container_width=True)
    st.markdown('<div class="note"><strong>Demostración académica.</strong> Los clientes, equipos y sensores son simulados. Una prioridad no confirma una avería real.</div>', unsafe_allow_html=True)

with register:
    st.markdown('<div class="section-head"><h2>Registrar diagnóstico</h2><p>La lectura puede crear una orden de servicio de forma automática</p></div>', unsafe_allow_html=True)
    with st.form("diagnostic_form"):
        client = st.selectbox("Cliente y equipo", [name for name, _ in CLIENTS])
        equipment = dict(CLIENTS)[client]
        st.caption(f"Equipo seleccionado: {equipment}")
        col1, col2, col3 = st.columns(3)
        temperature = col1.number_input("Temperatura del equipo (°C)", -10.0, 60.0, 27.0, 0.1)
        vibration = col2.number_input("Vibración (mm/s)", 0.0, 20.0, 3.0, 0.1)
        energy = col3.number_input("Consumo (kWh)", 0.0, 30.0, 8.0, 0.1)
        submit = st.form_submit_button("Analizar y registrar", type="primary", use_container_width=True)
    if submit:
        result, engine = interpret(temperature, vibration, energy)
        reading_id, ticket_id = add_reading(
            DB_PATH, client, equipment, temperature, vibration, energy, analysis=result
        )
        st.session_state["last_result"] = (reading_id, ticket_id, result, engine)
        st.rerun()
    if "last_result" in st.session_state:
        reading_id, ticket_id, result, engine = st.session_state["last_result"]
        level = html.escape(result["level"])
        order_text = f"Orden de servicio #{ticket_id} creada automáticamente." if ticket_id else "Sin orden: continuar el monitoreo."
        st.markdown(
            f'<div class="result-card"><div class="eyebrow">Lectura #{reading_id} · {html.escape(engine)}</div>'
            f'<h3 class="risk-{level.lower()}">Prioridad {level}</h3>'
            f'<p><strong>Diagnóstico:</strong> {html.escape(result["explanation"])}</p>'
            f'<p><strong>Acción sugerida:</strong> {html.escape(result["recommendation"])}</p>'
            f'<p class="ticket-notice">{html.escape(order_text)}</p></div>',
            unsafe_allow_html=True,
        )

with orders:
    st.markdown('<div class="section-head"><h2>Órdenes de servicio</h2><p>Seguimiento de solicitudes y exportación del trabajo pendiente</p></div>', unsafe_allow_html=True)
    ticket_frame = pd.DataFrame(tickets)
    display = {
        "id": "Orden", "created_at": "Fecha", "client": "Cliente", "equipment": "Equipo",
        "priority": "Prioridad", "status": "Estado", "recommendation": "Acción recomendada",
    }
    st.dataframe(ticket_frame[list(display)].rename(columns=display), use_container_width=True, hide_index=True)
    with st.container(border=True):
        st.markdown("### Actualizar una orden")
        c1, c2, c3 = st.columns([1, 1, 1])
        ticket_id = c1.selectbox("Número de orden", [row["id"] for row in tickets])
        current = next(row["status"] for row in tickets if row["id"] == ticket_id)
        status = c2.selectbox("Nuevo estado", STATUSES, index=STATUSES.index(current))
        c3.write("")
        c3.write("")
        if c3.button("Guardar estado", type="primary", use_container_width=True):
            update_ticket_status(DB_PATH, ticket_id, status)
            st.rerun()
    if st.button("Generar reportes CSV y JSON", type="primary"):
        export_tickets_csv(tickets, CSV_PATH)
        export_summary_json(readings, tickets, JSON_PATH)
        st.success("Reportes de servicio actualizados.")
    c1, c2 = st.columns(2)
    c1.download_button("Descargar órdenes CSV", ticket_frame.to_csv(index=False).encode("utf-8-sig"),
                       "climagest_ordenes.csv", "text/csv", use_container_width=True)
    current_summary = json.dumps({
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "metrics": stats,
        "tickets": tickets,
        "readings": readings,
    }, ensure_ascii=False, indent=2).encode("utf-8")
    c2.download_button("Descargar resumen JSON", current_summary,
                       "climagest_resumen.json", "application/json", use_container_width=True)

st.markdown('<div class="footer-note">ClimaGest · Sector servicios · Iconos <a href="https://www.flaticon.com/uicons" target="_blank">Uicons de Flaticon</a></div>', unsafe_allow_html=True)
