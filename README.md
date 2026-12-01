# ClimaGest

Prototipo académico para una **empresa de servicios de mantenimiento técnico de equipos de climatización**. Tres clientes y sus equipos generan lecturas simuladas de temperatura, vibración y consumo energético. El sistema clasifica cada lectura y crea automáticamente una orden de servicio cuando la prioridad es alta o urgente.

## Ejecutar

```powershell
docker compose up --build
```

Abrir `http://localhost:8501`. También se puede instalar `requirements.txt` y ejecutar `streamlit run app/main.py` desde esta carpeta.

## Modo local y pruebas

La clasificación y la recomendación funcionan sin clave. Para redactar una explicación con Gemini, coloca `GEMINI_API_KEY` en un archivo `.env` local dentro de esta carpeta (usa `.env.example` como referencia) y ejecuta `docker compose up --build`. El modelo predeterminado es `gemini-3.5-flash-lite` y puede cambiarse con `GEMINI_MODEL`. La prioridad siempre se calcula con reglas locales. Si la API falla, la web usa la explicación local y lo indica.

El informe describe una prueba previa con Gemini y una orden creada desde la web. Para repetirla, cada usuario debe configurar su propia clave localmente. `.env` está excluido de Git y del contexto de Docker; al crear el ZIP se debe comprobar expresamente que tampoco se incluya.

```powershell
pytest -q
python -m automation.generate_report
```

La base de ejemplo está en `data/climagest.db`. El generador crea 72 lecturas de 24 horas para tres equipos y 19 órdenes; las lecturas son **simuladas**. Los reportes CSV y JSON están en `data/`.

## Estructura

- `app/core.py`: reglas, persistencia SQLite y automatización de órdenes.
- `app/ai_service.py`: prompt específico, explicación con Gemini y respaldo local.
- `app/main.py`, `app/style.css`: interfaz Streamlit responsiva.
- `tests/`: pruebas de reglas, persistencia, exportación y modo local.
- `.github/workflows/`: integración continua de las pruebas.
- `docs/`: capturas reales del prototipo.

Los iconos UIcons de Flaticon se cargan desde su CDN; se reconoce su autoría en la interfaz. En un entorno sin conexión se mantienen los textos y controles funcionales, aunque los iconos externos pueden no mostrarse.

## Evidencia de GitHub Actions

Publicar el contenido de `codigo_fuente/` como raíz del repositorio para que GitHub encuentre `.github/workflows/ci.yml`. El flujo se inicia con un push, una solicitud de cambios o manualmente desde Actions; ejecuta pytest, guarda el resultado como artefacto y construye la imagen Docker. Una definición de workflow no demuestra que se haya ejecutado: conservar el enlace y una captura de una ejecución exitosa antes de afirmarlo en el informe. No subir `.env`, claves ni la carpeta `.local_deps/`.
