from streamlit.testing.v1 import AppTest


def test_registration_creates_urgent_order(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIMAGEST_DB", str(tmp_path / "ui.db"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    app = AppTest.from_file("app/main.py", default_timeout=30).run()
    assert not app.exception
    app.button[0].click().run()
    assert not app.exception
    app.selectbox[0].select("Tienda Sur")
    app.number_input[0].set_value(38.0)
    app.number_input[1].set_value(9.0)
    app.number_input[2].set_value(17.0)
    app.button(key="FormSubmitter:diagnostic_form-Analizar y registrar").click().run()
    assert not app.exception
    assert any("Orden de servicio #20 creada automáticamente" in item.value for item in app.markdown)
