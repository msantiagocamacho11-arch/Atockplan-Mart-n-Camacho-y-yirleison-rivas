# 📦 StockPlanta

Portal web de **control de inventarios** para una fábrica de empaques plásticos (empresa ficticia).
Proyecto académico de Ingeniería Industrial hecho con Python, Streamlit, Pandas y Plotly.

**Problema:** la bodega no sabe a tiempo qué productos están bajo el stock mínimo, y eso causa paradas de producción y compras de emergencia.
**Objetivo:** registrar entradas y salidas, detectar productos en riesgo y calcular cuánto reponer y cuánto cuesta.

## Módulos
| Módulo | Qué hace |
|---|---|
| Inicio | Empresa, problema, objetivo y situación actual calculada |
| Dashboard | 4 indicadores, alertas y 2 gráficos interactivos |
| Registros | Crear, consultar, buscar, filtrar, editar y eliminar (con confirmación) productos |
| Operaciones | Entradas/salidas de stock y cálculo de reposición (punto de reorden) |
| Reportes | Tabla filtrable, estadísticas y descarga CSV |
| Acerca de | Autor, tecnologías, uso de IA y limitaciones |

> ⚠️ Los datos son **ficticios** y viven en `st.session_state`: **no son permanentes ni se comparten entre usuarios**. Al recargar la página vuelven a los valores de ejemplo. No ingreses información real.

## Instalación (Windows)
```bat
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```
(Si `python` no funciona, usa `py`. En Linux/macOS: `.venv/bin/python`.)

## Ejecución
```bat
.\.venv\Scripts\python.exe -m streamlit run app.py
```
Abre la dirección *Local URL* (normalmente http://localhost:8501). Detén con `Ctrl+C`.

## Pruebas
Automáticas (navegación, crear, editar, eliminar, operación válida e inválida, indicadores, CSV, lista vacía):
```bat
.\.venv\Scripts\python.exe test_app.py
```
Manuales sugeridas: en **Operaciones** registra una salida de 200 unidades de `SP-001` (el stock baja de 1200 a 1000); intenta una salida de 10.000.000 (error y sin cambios); en **Reportes** filtra por estado y descarga el CSV.

## Publicación
1. **GitHub:** crea un repositorio público y sube `app.py`, `requirements.txt`, `README.md`, `.gitignore` y `test_app.py` (nunca `.venv`, `__pycache__`, `.env` ni secretos).
2. **Streamlit Community Cloud:** entra a https://share.streamlit.io con tu cuenta de GitHub → *Create app* → elige repositorio, rama `main` y archivo `app.py` → *Deploy*. Deja *Secrets* vacío.
3. Abre la URL `.streamlit.app` en una ventana privada y comprueba los seis módulos.

## Personalización
Cambia tu alias en la constante `AUTOR` al inicio de `app.py` (módulo *Acerca de*).
