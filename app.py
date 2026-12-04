"""StockPlanta - Portal de control de inventarios para una fábrica de empaques plásticos.

Proyecto académico de Ingeniería Industrial. Todos los datos son ficticios y viven
únicamente en st.session_state: no son permanentes ni se comparten entre usuarios.
"""

import math
import re
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

# ---------------------------------------------------------------------------
# CONSTANTES DEL PORTAL (valores fijos que usa todo el programa)
# ---------------------------------------------------------------------------
NOMBRE_PORTAL = "StockPlanta"
NOMBRE_EMPRESA = "EmpaquesAndinos S.A.S. (empresa ficticia)"
AUTOR = "Estudiante de Ingeniería Industrial"  # Cambia este alias por el tuyo
CATEGORIAS = ["Resinas", "Insumos", "Empaques", "Repuestos"]
ESTADOS = ["Normal", "Bajo mínimo", "Agotado"]
MAXIMO_UNIDADES = 1_000_000      # Tope razonable de unidades por producto
MAXIMO_COSTO = 10_000_000.0      # Tope razonable de costo unitario (COP)

# Paleta coherente en todo el portal
COLOR_PRINCIPAL = "#0F4C5C"
COLOR_ACENTO = "#E36414"
COLOR_OK = "#2A9D8F"
COLOR_ALERTA = "#C0392B"

COLUMNAS = ["id", "producto", "categoria", "stock_actual", "stock_minimo",
            "costo_unitario", "actualizado"]

# Nombres amigables para mostrar las columnas en pantalla y en los CSV
NOMBRES_COLUMNAS = {
    "id": "ID", "producto": "Producto", "categoria": "Categoría",
    "stock_actual": "Stock actual", "stock_minimo": "Stock mínimo",
    "costo_unitario": "Costo unitario (COP)", "actualizado": "Última actualización",
    "valor_total": "Valor total (COP)", "estado": "Estado",
    "id_movimiento": "ID movimiento", "id_producto": "ID producto",
    "tipo": "Tipo", "cantidad": "Cantidad", "valor_movimiento": "Valor (COP)",
    "fecha": "Fecha",
}

st.set_page_config(page_title=NOMBRE_PORTAL, page_icon="📦", layout="wide")

# Estilos (solo CSS) para las tarjetas de indicadores y los títulos
st.markdown(
    f"""
    <style>
    .tarjeta {{background:#ffffff; border:1px solid #dfe6e9; border-left:6px solid {COLOR_PRINCIPAL};
               border-radius:10px; padding:14px 18px; min-height:112px; box-shadow:0 1px 3px rgba(0,0,0,.06);}}
    .tarjeta .etiqueta {{color:#5f6b73; font-size:.85rem; margin-bottom:2px;}}
    .tarjeta .valor {{color:{COLOR_PRINCIPAL}; font-size:1.8rem; font-weight:700; line-height:1.2;}}
    .tarjeta.alerta {{border-left-color:{COLOR_ALERTA};}}
    .tarjeta.alerta .valor {{color:{COLOR_ALERTA};}}
    .tarjeta.ok {{border-left-color:{COLOR_OK};}}
    h1, h2, h3 {{color:{COLOR_PRINCIPAL};}}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# ETAPA 1 - DATOS: registros de ejemplo y estado de la sesión
# ---------------------------------------------------------------------------
def crear_datos_ejemplo():
    """Devuelve (productos, movimientos) ficticios como listas de diccionarios."""
    hoy = date.today().isoformat()
    productos = [
        # id, producto, categoría, stock actual, stock mínimo, costo unitario
        ("SP-001", "Resina polietileno HD (kg)", "Resinas", 1200, 800, 6500.0),
        ("SP-002", "Resina polipropileno (kg)", "Resinas", 450, 600, 7200.0),
        ("SP-003", "Masterbatch azul (kg)", "Insumos", 85, 50, 18500.0),
        ("SP-004", "Bolsas plásticas 30x40 (und)", "Empaques", 5200, 3000, 120.0),
        ("SP-005", "Cajas de cartón corrugado (und)", "Empaques", 0, 400, 2300.0),
        ("SP-006", "Cinta de embalaje (rollo)", "Empaques", 640, 300, 3100.0),
        ("SP-007", "Etiquetas adhesivas (und)", "Insumos", 2500, 2000, 45.0),
        ("SP-008", "Lubricante industrial (galón)", "Insumos", 18, 20, 38000.0),
        ("SP-009", "Banda transportadora (repuesto)", "Repuestos", 6, 3, 420000.0),
        ("SP-010", "Resistencia sellador térmico", "Repuestos", 2, 4, 95000.0),
    ]
    lista_productos = [
        dict(zip(COLUMNAS, (*fila, hoy))) for fila in productos
    ]
    movimientos = [
        ("MV-001", "SP-001", "Resina polietileno HD (kg)", "Entrada", 500, 6500.0),
        ("MV-002", "SP-002", "Resina polipropileno (kg)", "Salida", 350, 7200.0),
        ("MV-003", "SP-004", "Bolsas plásticas 30x40 (und)", "Salida", 1800, 120.0),
        ("MV-004", "SP-005", "Cajas de cartón corrugado (und)", "Salida", 400, 2300.0),
        ("MV-005", "SP-008", "Lubricante industrial (galón)", "Salida", 6, 38000.0),
        ("MV-006", "SP-006", "Cinta de embalaje (rollo)", "Entrada", 240, 3100.0),
    ]
    lista_movimientos = [
        {"id_movimiento": m[0], "id_producto": m[1], "producto": m[2], "tipo": m[3],
         "cantidad": m[4], "valor_movimiento": m[4] * m[5], "fecha": hoy}
        for m in movimientos
    ]
    return lista_productos, lista_movimientos


def inicializar_sesion():
    """Carga los datos de ejemplo solo la primera vez que se abre la sesión."""
    if "productos" not in st.session_state:
        productos, movimientos = crear_datos_ejemplo()
        st.session_state["productos"] = productos
        st.session_state["movimientos"] = movimientos
        st.session_state["version_formulario"] = 0   # Se usa para limpiar formularios
        st.session_state["resultado_reposicion"] = None


def calcular_estado(stock_actual, stock_minimo):
    """Clasifica un producto según su stock (condicionales y operadores relacionales)."""
    if stock_actual == 0:
        return "Agotado"
    elif stock_actual < stock_minimo:
        return "Bajo mínimo"
    return "Normal"


def obtener_dataframe_productos():
    """Convierte la lista de productos en DataFrame y calcula valor y estado."""
    tabla = pd.DataFrame(st.session_state["productos"], columns=COLUMNAS)
    # Valor total = stock x costo unitario (operador aritmético)
    tabla["valor_total"] = tabla["stock_actual"] * tabla["costo_unitario"]
    tabla["estado"] = [
        calcular_estado(stock, minimo)
        for stock, minimo in zip(tabla["stock_actual"], tabla["stock_minimo"])
    ]
    return tabla


def obtener_dataframe_movimientos():
    columnas = ["id_movimiento", "id_producto", "producto", "tipo", "cantidad",
                "valor_movimiento", "fecha"]
    return pd.DataFrame(st.session_state["movimientos"], columns=columnas)


def formato_pesos(valor):
    """Da formato de pesos colombianos: 1234567.5 -> $1.234.568."""
    return "$" + f"{valor:,.0f}".replace(",", ".")


def mostrar_tabla(tabla, clave):
    """Muestra un DataFrame con nombres en español y moneda formateada."""
    configuracion = {
        "Costo unitario (COP)": st.column_config.NumberColumn(format="$%,.0f"),
        "Valor total (COP)": st.column_config.NumberColumn(format="$%,.0f"),
        "Valor (COP)": st.column_config.NumberColumn(format="$%,.0f"),
    }
    st.dataframe(tabla.rename(columns=NOMBRES_COLUMNAS), hide_index=True,
                 width="stretch", column_config=configuracion, key=clave)


def selector_producto(texto, clave):
    """Selector de productos: muestra 'ID - nombre' y devuelve solo el ID (o None)."""
    etiquetas = [f"{p['id']} - {p['producto']}" for p in st.session_state["productos"]]
    elegida = st.selectbox(texto, etiquetas, key=clave)
    return elegida.split(" - ")[0] if elegida else None


def buscar_producto(id_producto):
    """Devuelve el diccionario del producto o None si no existe."""
    for producto in st.session_state["productos"]:
        if producto["id"] == id_producto:
            return producto
    return None


def siguiente_id():
    """Sugiere el siguiente identificador libre: SP-011, SP-012..."""
    numeros = [0]
    for producto in st.session_state["productos"]:
        coincidencia = re.fullmatch(r"SP-(\d+)", producto["id"])
        if coincidencia:
            numeros.append(int(coincidencia.group(1)))
    return f"SP-{max(numeros) + 1:03d}"


def guardar_mensaje(tipo, texto):
    """Guarda un mensaje para mostrarlo después de recargar la página."""
    st.session_state["mensaje_pendiente"] = (tipo, texto)


def mostrar_mensaje_pendiente():
    pendiente = st.session_state.pop("mensaje_pendiente", None)
    if pendiente:
        tipo, texto = pendiente
        if tipo == "exito":
            st.success(texto)
        elif tipo == "error":
            st.error(texto)
        else:
            st.warning(texto)


def tarjeta(etiqueta, valor, clase=""):
    st.markdown(
        f'<div class="tarjeta {clase}"><div class="etiqueta">{etiqueta}</div>'
        f'<div class="valor">{valor}</div></div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# VALIDACIONES (si devuelven errores, NO se modifica ningún dato)
# ---------------------------------------------------------------------------
def validar_producto(id_producto, nombre, categoria, stock_actual, stock_minimo,
                     costo_unitario, id_original=None):
    """Devuelve una lista de mensajes de error; lista vacía = datos válidos."""
    errores = []
    if not id_producto.strip():
        errores.append("El identificador no puede estar vacío.")
    elif not re.fullmatch(r"[A-Z0-9\-]{3,15}", id_producto.strip().upper()):
        errores.append("El identificador solo admite letras, números y guion (3 a 15 caracteres).")
    # Identificador duplicado (solo importa si es un registro nuevo)
    if id_original is None and buscar_producto(id_producto.strip().upper()) is not None:
        errores.append(f"El identificador {id_producto.strip().upper()} ya existe.")
    if not nombre.strip():
        errores.append("El nombre del producto no puede estar vacío.")
    if categoria not in CATEGORIAS:
        errores.append("Selecciona una categoría válida.")
    if stock_actual < 0 or stock_actual > MAXIMO_UNIDADES:
        errores.append(f"El stock actual debe estar entre 0 y {MAXIMO_UNIDADES:,}.")
    if stock_minimo <= 0 or stock_minimo > MAXIMO_UNIDADES:
        errores.append(f"El stock mínimo debe estar entre 1 y {MAXIMO_UNIDADES:,}.")
    if costo_unitario <= 0 or costo_unitario > MAXIMO_COSTO:
        errores.append("El costo unitario debe ser mayor que 0 y no superar $10.000.000.")
    return errores


def registrar_movimiento(id_producto, tipo, cantidad):
    """Aplica una entrada o salida. Devuelve (exito: bool, mensaje: str).

    Si algo es inválido NO se modifica el inventario ni el historial.
    """
    producto = buscar_producto(id_producto)
    if producto is None:
        return False, "El producto seleccionado no existe."
    if tipo not in ("Entrada", "Salida"):
        return False, "El tipo de movimiento debe ser Entrada o Salida."
    if cantidad <= 0:
        return False, "La cantidad debe ser mayor que cero."
    if tipo == "Salida" and cantidad > producto["stock_actual"]:
        # Operación inconsistente: no se puede sacar más de lo que hay
        return False, (f"Salida rechazada: solicitas {cantidad:,} unidades y solo hay "
                       f"{producto['stock_actual']:,} disponibles.")
    if tipo == "Entrada" and producto["stock_actual"] + cantidad > MAXIMO_UNIDADES:
        return False, f"Entrada rechazada: el stock no puede superar {MAXIMO_UNIDADES:,} unidades."

    stock_anterior = producto["stock_actual"]
    if tipo == "Entrada":
        producto["stock_actual"] = stock_anterior + cantidad
    else:
        producto["stock_actual"] = stock_anterior - cantidad
    producto["actualizado"] = date.today().isoformat()

    numero = len(st.session_state["movimientos"]) + 1
    st.session_state["movimientos"].append({
        "id_movimiento": f"MV-{numero:03d}",
        "id_producto": id_producto,
        "producto": producto["producto"],
        "tipo": tipo,
        "cantidad": cantidad,
        "valor_movimiento": cantidad * producto["costo_unitario"],
        "fecha": date.today().isoformat(),
    })
    estado = calcular_estado(producto["stock_actual"], producto["stock_minimo"])
    return True, (f"{tipo} registrada: {producto['producto']} pasó de {stock_anterior:,} a "
                  f"{producto['stock_actual']:,} unidades (estado: {estado}).")


# ---------------------------------------------------------------------------
# MÓDULO 1 - INICIO
# ---------------------------------------------------------------------------
def pagina_inicio():
    st.title(f"📦 {NOMBRE_PORTAL}")
    st.subheader("Control de inventarios para una fábrica de empaques plásticos")
    columna_a, columna_b = st.columns(2)
    with columna_a:
        st.markdown("### 🏭 La empresa")
        st.write(f"**{NOMBRE_EMPRESA}** fabrica bolsas, cajas y películas plásticas. "
                 "Su bodega guarda resinas, insumos, material de empaque y repuestos "
                 "para las máquinas de la planta.")
        st.markdown("### ⚠️ El problema")
        st.write("La bodega no sabe en tiempo real qué productos están por debajo del "
                 "stock mínimo. Esto genera **paradas de producción por faltantes** y "
                 "compras de emergencia más costosas.")
    with columna_b:
        st.markdown("### 🎯 Objetivo")
        st.write("Registrar entradas y salidas, **detectar a tiempo los productos en "
                 "riesgo de agotarse** y calcular cuánto reponer y cuánto cuesta, "
                 "para decidir compras con datos.")
        st.markdown("### 🧭 Cómo usar el portal")
        st.write("Usa el menú lateral: consulta el **Dashboard**, administra los "
                 "**Registros**, ejecuta **Operaciones** (movimientos y reposición) y "
                 "exporta un **Reporte** en CSV.")

    tabla = obtener_dataframe_productos()
    en_riesgo = int((tabla["estado"] != "Normal").sum()) if not tabla.empty else 0
    st.markdown("### 📌 Situación actual (calculada con los registros de tu sesión)")
    c1, c2, c3 = st.columns(3)
    with c1:
        tarjeta("Productos en bodega", len(tabla))
    with c2:
        tarjeta("Valor del inventario", formato_pesos(tabla["valor_total"].sum()))
    with c3:
        tarjeta("Productos en riesgo", en_riesgo, "alerta" if en_riesgo else "ok")

    st.info("ℹ️ Los datos son **ficticios** y se guardan solo en la memoria de tu sesión "
            "(`st.session_state`). **No son permanentes** ni se comparten entre usuarios: "
            "si recargas la página, vuelven a los valores de ejemplo.")


# ---------------------------------------------------------------------------
# MÓDULO 2 - DASHBOARD
# ---------------------------------------------------------------------------
def pagina_dashboard():
    st.title("📊 Dashboard")
    tabla = obtener_dataframe_productos()
    if tabla.empty:
        # Caso de lista vacía: evita divisiones por cero y gráficos sin datos
        st.info("No hay productos registrados. Crea uno en el módulo **Registros**.")
        return

    total_productos = len(tabla)
    valor_inventario = tabla["valor_total"].sum()
    bajo_minimo = int((tabla["estado"] == "Bajo mínimo").sum())
    agotados = int((tabla["estado"] == "Agotado").sum())
    productos_en_riesgo = bajo_minimo + agotados
    # Porcentaje de productos en riesgo (total_productos > 0 está garantizado arriba)
    porcentaje_riesgo = productos_en_riesgo / total_productos * 100

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        tarjeta("Productos registrados", total_productos)
    with c2:
        tarjeta("Valor del inventario", formato_pesos(valor_inventario))
    with c3:
        tarjeta("Productos bajo mínimo o agotados", productos_en_riesgo,
                "alerta" if productos_en_riesgo else "ok")
    with c4:
        tarjeta("Porcentaje en riesgo", f"{porcentaje_riesgo:.1f} %",
                "alerta" if porcentaje_riesgo > 30 else "ok")

    st.markdown("### 🔔 Alertas")
    if agotados == 0 and bajo_minimo == 0:
        st.success("Todos los productos están por encima de su stock mínimo.")
    for _, fila in tabla[tabla["estado"] == "Agotado"].iterrows():
        st.error(f"**{fila['producto']}** está AGOTADO (mínimo requerido: {fila['stock_minimo']:,}).")
    for _, fila in tabla[tabla["estado"] == "Bajo mínimo"].iterrows():
        faltante = fila["stock_minimo"] - fila["stock_actual"]
        st.warning(f"**{fila['producto']}**: quedan {fila['stock_actual']:,} y el mínimo es "
                   f"{fila['stock_minimo']:,} (faltan {faltante:,} unidades).")
    if porcentaje_riesgo > 30:
        st.error(f"Más del 30 % del catálogo está en riesgo ({porcentaje_riesgo:.1f} %). "
                 "Prioriza compras de reposición.")

    grafico_a, grafico_b = st.columns(2)
    with grafico_a:
        # Gráfico 1: qué porcentaje del stock mínimo cubre el stock actual (100 % = justo en el mínimo)
        # stock_minimo siempre es > 0 (validado al crear/editar), así que no hay división por cero
        cobertura = tabla.copy()
        cobertura["cobertura_pct"] = cobertura["stock_actual"] / cobertura["stock_minimo"] * 100
        figura = px.bar(cobertura, x="id", y="cobertura_pct", color="estado",
                        title="Cobertura del stock mínimo por producto (%)",
                        hover_data={"producto": True, "stock_actual": True, "stock_minimo": True},
                        color_discrete_map={"Normal": COLOR_OK, "Bajo mínimo": COLOR_ACENTO,
                                            "Agotado": COLOR_ALERTA},
                        labels={"id": "Producto", "cobertura_pct": "% del stock mínimo", "estado": "Estado"})
        figura.add_hline(y=100, line_dash="dash", line_color=COLOR_PRINCIPAL,
                         annotation_text="Stock mínimo (100 %)")
        st.plotly_chart(figura, width="stretch", key="grafico_stock_minimo")
    with grafico_b:
        # Gráfico 2: valor del inventario por categoría
        por_categoria = tabla.groupby("categoria", as_index=False)["valor_total"].sum()
        figura2 = px.pie(por_categoria, names="categoria", values="valor_total", hole=0.45,
                         title="Valor del inventario por categoría",
                         color_discrete_sequence=[COLOR_PRINCIPAL, COLOR_ACENTO, COLOR_OK, "#8E9AAF"])
        st.plotly_chart(figura2, width="stretch", key="grafico_valor_categoria")


# ---------------------------------------------------------------------------
# MÓDULO 3 - REGISTROS (crear, consultar, editar, eliminar)
# ---------------------------------------------------------------------------
def pagina_registros():
    st.title("🗂️ Registros de productos")
    pestana_consultar, pestana_crear, pestana_editar, pestana_eliminar = st.tabs(
        ["🔍 Consultar", "➕ Crear", "✏️ Editar", "🗑️ Eliminar"])

    with pestana_consultar:
        tabla = obtener_dataframe_productos()
        if tabla.empty:
            st.info("No hay productos registrados todavía.")
        else:
            col_buscar, col_cat, col_est = st.columns([2, 1, 1])
            texto = col_buscar.text_input("Buscar por ID o nombre", key="consulta_texto")
            categorias = col_cat.multiselect("Categoría", CATEGORIAS, key="consulta_categoria")
            estados = col_est.multiselect("Estado", ESTADOS, key="consulta_estado")
            if texto.strip():
                patron = texto.strip()
                tabla = tabla[tabla["id"].str.contains(patron, case=False, regex=False)
                              | tabla["producto"].str.contains(patron, case=False, regex=False)]
            if categorias:
                tabla = tabla[tabla["categoria"].isin(categorias)]
            if estados:
                tabla = tabla[tabla["estado"].isin(estados)]
            st.caption(f"{len(tabla)} producto(s) encontrado(s).")
            if tabla.empty:
                st.warning("Ningún producto coincide con la búsqueda o los filtros.")
            else:
                mostrar_tabla(tabla, "tabla_consulta")

    with pestana_crear:
        version = st.session_state["version_formulario"]
        with st.form(f"formulario_crear_{version}"):
            st.write("Completa los datos del nuevo producto (ficticio).")
            id_nuevo = st.text_input("Identificador único", value=siguiente_id(),
                                     key=f"crear_id_{version}")
            nombre_nuevo = st.text_input("Nombre del producto", key=f"crear_nombre_{version}")
            categoria_nueva = st.selectbox("Categoría", CATEGORIAS, key=f"crear_cat_{version}")
            col1, col2, col3 = st.columns(3)
            stock_nuevo = col1.number_input("Stock actual", min_value=0, step=1, value=0,
                                            key=f"crear_stock_{version}")
            minimo_nuevo = col2.number_input("Stock mínimo", min_value=0, step=1, value=1,
                                             key=f"crear_min_{version}")
            costo_nuevo = col3.number_input("Costo unitario (COP)", min_value=0.0, step=100.0,
                                            value=0.0, key=f"crear_costo_{version}")
            enviar = st.form_submit_button("Guardar producto", type="primary")
        if enviar:
            id_limpio = id_nuevo.strip().upper()
            errores = validar_producto(id_nuevo, nombre_nuevo, categoria_nueva,
                                       int(stock_nuevo), int(minimo_nuevo), float(costo_nuevo))
            if errores:
                for error in errores:
                    st.error(error)
            else:
                st.session_state["productos"].append({
                    "id": id_limpio, "producto": nombre_nuevo.strip(),
                    "categoria": categoria_nueva, "stock_actual": int(stock_nuevo),
                    "stock_minimo": int(minimo_nuevo), "costo_unitario": float(costo_nuevo),
                    "actualizado": date.today().isoformat()})
                st.session_state["version_formulario"] += 1   # Limpia el formulario
                guardar_mensaje("exito", f"Producto {id_limpio} creado correctamente.")
                st.rerun()

    with pestana_editar:
        productos = st.session_state["productos"]
        if not productos:
            st.info("No hay productos para editar.")
        else:
            id_editar = selector_producto("Producto a editar", "editar_selector")
            actual = buscar_producto(id_editar)
            with st.form(f"formulario_editar_{id_editar}"):
                st.caption(f"El identificador {id_editar} no se puede cambiar.")
                nombre_nuevo = st.text_input("Nombre del producto", value=actual["producto"],
                                             key=f"editar_nombre_{id_editar}")
                categoria_nueva = st.selectbox(
                    "Categoría", CATEGORIAS, index=CATEGORIAS.index(actual["categoria"]),
                    key=f"editar_cat_{id_editar}")
                col1, col2, col3 = st.columns(3)
                stock_nuevo = col1.number_input("Stock actual", min_value=0, step=1,
                                                value=int(actual["stock_actual"]),
                                                key=f"editar_stock_{id_editar}")
                minimo_nuevo = col2.number_input("Stock mínimo", min_value=0, step=1,
                                                 value=int(actual["stock_minimo"]),
                                                 key=f"editar_min_{id_editar}")
                costo_nuevo = col3.number_input("Costo unitario (COP)", min_value=0.0, step=100.0,
                                                value=float(actual["costo_unitario"]),
                                                key=f"editar_costo_{id_editar}")
                enviar_edicion = st.form_submit_button("Guardar cambios", type="primary")
            if enviar_edicion:
                errores = validar_producto(id_editar, nombre_nuevo, categoria_nueva,
                                           int(stock_nuevo), int(minimo_nuevo),
                                           float(costo_nuevo), id_original=id_editar)
                if errores:
                    for error in errores:
                        st.error(error)
                else:
                    actual.update({"producto": nombre_nuevo.strip(), "categoria": categoria_nueva,
                                   "stock_actual": int(stock_nuevo), "stock_minimo": int(minimo_nuevo),
                                   "costo_unitario": float(costo_nuevo),
                                   "actualizado": date.today().isoformat()})
                    guardar_mensaje("exito", f"Producto {id_editar} actualizado.")
                    st.rerun()

    with pestana_eliminar:
        productos = st.session_state["productos"]
        if not productos:
            st.info("No hay productos para eliminar.")
        else:
            with st.form("formulario_eliminar"):
                id_borrar = selector_producto("Producto a eliminar", "eliminar_selector")
                confirmado = st.checkbox("Confirmo que quiero eliminar este producto",
                                         key="eliminar_confirmacion")
                enviar_borrado = st.form_submit_button("Eliminar producto")
            if enviar_borrado:
                if not confirmado:
                    st.error("Debes marcar la confirmación para eliminar. No se borró nada.")
                else:
                    st.session_state["productos"] = [
                        p for p in st.session_state["productos"] if p["id"] != id_borrar]
                    guardar_mensaje("exito", f"Producto {id_borrar} eliminado.")
                    st.rerun()


# ---------------------------------------------------------------------------
# MÓDULO 4 - OPERACIONES
# ---------------------------------------------------------------------------
def calcular_reposicion(stock_actual, stock_minimo, costo_unitario, consumo_diario,
                        dias_entrega, stock_seguridad):
    """Calcula el punto de reorden, la cobertura y la cantidad sugerida a pedir.

    Se asume consumo_diario > 0 y dias_entrega > 0 (validado antes de llamar).
    """
    # Punto de reorden = consumo durante el plazo de entrega + stock de seguridad
    punto_reorden = consumo_diario * dias_entrega + stock_seguridad
    # Cobertura: cuántos días alcanza el stock con el consumo actual
    cobertura_dias = stock_actual / consumo_diario
    # Nivel objetivo: punto de reorden + stock mínimo; se pide lo que falte para llegar
    nivel_objetivo = punto_reorden + stock_minimo
    cantidad_sugerida = max(0, math.ceil(nivel_objetivo - stock_actual))
    return {
        "punto_reorden": punto_reorden,
        "cobertura_dias": cobertura_dias,
        "nivel_objetivo": nivel_objetivo,
        "cantidad_sugerida": cantidad_sugerida,
        "costo_estimado": cantidad_sugerida * costo_unitario,
        "debe_reponer": stock_actual <= punto_reorden,
    }


def pagina_operaciones():
    st.title("⚙️ Operaciones")
    productos = st.session_state["productos"]
    if not productos:
        st.info("No hay productos. Crea al menos uno en **Registros** para operar.")
        return
    pestana_mov, pestana_rep = st.tabs(["🔄 Entradas y salidas", "🛒 Cálculo de reposición"])

    with pestana_mov:
        st.write("Registra una **entrada** (compra o producción) o una **salida** (consumo o despacho). "
                 "Una salida mayor al stock disponible se rechaza.")
        with st.form("formulario_movimiento"):
            id_mov = selector_producto("Producto", "mov_producto")
            tipo_mov = st.radio("Tipo de movimiento", ["Entrada", "Salida"], horizontal=True,
                                key="mov_tipo")
            cantidad_mov = st.number_input("Cantidad (unidades)", min_value=0, step=1, value=0,
                                           key="mov_cantidad")
            enviar_mov = st.form_submit_button("Registrar movimiento", type="primary")
        if enviar_mov:
            exito, mensaje = registrar_movimiento(id_mov, tipo_mov, int(cantidad_mov))
            if exito:
                guardar_mensaje("exito", mensaje)
                st.rerun()
            else:
                st.error(mensaje)   # Operación inválida: los datos quedan intactos
        with st.expander("Ver inventario actual"):
            mostrar_tabla(obtener_dataframe_productos(), "tabla_operaciones")

    with pestana_rep:
        st.write("Calcula cuánto pedir de un producto según su consumo y el plazo del proveedor.")
        with st.form("formulario_reposicion"):
            id_rep = selector_producto("Producto", "rep_producto")
            col1, col2, col3 = st.columns(3)
            consumo = col1.number_input("Consumo diario (unidades/día)", min_value=0.0, step=1.0,
                                        value=0.0, key="rep_consumo")
            dias = col2.number_input("Días de entrega del proveedor", min_value=0, step=1,
                                     value=0, key="rep_dias")
            seguridad = col3.number_input("Stock de seguridad (unidades)", min_value=0, step=1,
                                          value=0, key="rep_seguridad")
            registrar = st.checkbox("Registrar la entrada sugerida en el inventario",
                                    key="rep_registrar")
            enviar_rep = st.form_submit_button("Calcular reposición", type="primary")
        if enviar_rep:
            producto = buscar_producto(id_rep)
            # Validaciones: evitan división por cero y valores sin sentido
            if consumo <= 0:
                st.error("El consumo diario debe ser mayor que cero (se divide entre él).")
            elif dias <= 0:
                st.error("Los días de entrega deben ser al menos 1.")
            else:
                resultado = calcular_reposicion(
                    producto["stock_actual"], producto["stock_minimo"],
                    producto["costo_unitario"], float(consumo), int(dias), int(seguridad))
                resultado["producto"] = producto["producto"]
                resultado["mensaje_registro"] = ""
                if registrar:
                    if resultado["cantidad_sugerida"] == 0:
                        resultado["mensaje_registro"] = "No se registró entrada: no hace falta reponer."
                    else:
                        exito, mensaje = registrar_movimiento(
                            id_rep, "Entrada", resultado["cantidad_sugerida"])
                        resultado["mensaje_registro"] = mensaje
                st.session_state["resultado_reposicion"] = resultado
                st.rerun()

        resultado = st.session_state.get("resultado_reposicion")
        if resultado:
            st.markdown(f"#### Resultado para {resultado['producto']}")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Punto de reorden", f"{resultado['punto_reorden']:,.0f} und")
            m2.metric("Cobertura", f"{resultado['cobertura_dias']:,.1f} días")
            m3.metric("Cantidad sugerida", f"{resultado['cantidad_sugerida']:,} und")
            m4.metric("Costo estimado", formato_pesos(resultado["costo_estimado"]))
            if resultado["debe_reponer"]:
                st.warning("El stock (al momento del cálculo) estaba en o bajo el punto de reorden: conviene pedir.")
            else:
                st.success("El stock estaba sobre el punto de reorden: no es urgente pedir.")
            if resultado["mensaje_registro"]:
                st.info(resultado["mensaje_registro"])


# ---------------------------------------------------------------------------
# MÓDULO 5 - REPORTES
# ---------------------------------------------------------------------------
def pagina_reportes():
    st.title("📑 Reportes")
    tabla = obtener_dataframe_productos()
    if tabla.empty:
        st.info("No hay datos para reportar.")
        return

    pestana_inv, pestana_mov = st.tabs(["📦 Inventario", "🔄 Movimientos"])
    with pestana_inv:
        col1, col2, col3 = st.columns(3)
        categorias = col1.multiselect("Categoría", CATEGORIAS, key="rep_inv_categoria")
        estados = col2.multiselect("Estado", ESTADOS, key="rep_inv_estado")
        valor_minimo = col3.number_input("Valor total mínimo (COP)", min_value=0.0, step=10000.0,
                                         value=0.0, key="rep_inv_valor")
        filtrada = tabla
        if categorias:
            filtrada = filtrada[filtrada["categoria"].isin(categorias)]
        if estados:
            filtrada = filtrada[filtrada["estado"].isin(estados)]
        filtrada = filtrada[filtrada["valor_total"] >= valor_minimo]

        if filtrada.empty:
            st.warning("Ningún registro cumple los filtros seleccionados.")
        else:
            mostrar_tabla(filtrada, "tabla_reporte_inventario")
            st.markdown("#### Estadísticas del filtro")
            e1, e2, e3, e4 = st.columns(4)
            e1.metric("Registros", len(filtrada))
            e2.metric("Valor total", formato_pesos(filtrada["valor_total"].sum()))
            e3.metric("Stock promedio", f"{filtrada['stock_actual'].mean():,.1f} und")
            e4.metric("Costo unitario máximo", formato_pesos(filtrada["costo_unitario"].max()))
            resumen = filtrada.groupby("categoria").agg(
                productos=("id", "count"), unidades=("stock_actual", "sum"),
                valor_total=("valor_total", "sum")).reset_index()
            st.dataframe(resumen.rename(columns={
                "categoria": "Categoría", "productos": "Productos", "unidades": "Unidades",
                "valor_total": "Valor total (COP)"}), hide_index=True, width="stretch",
                column_config={"Valor total (COP)": st.column_config.NumberColumn(format="$%,.0f")})
            # Exportación CSV de lo que se ve en pantalla (utf-8-sig para abrir bien en Excel)
            csv_inventario = filtrada.rename(columns=NOMBRES_COLUMNAS).to_csv(
                index=False).encode("utf-8-sig")
            st.download_button("⬇️ Descargar inventario filtrado (CSV)", csv_inventario,
                               file_name="inventario_stockplanta.csv", mime="text/csv",
                               key="descarga_inventario")

    with pestana_mov:
        movimientos = obtener_dataframe_movimientos()
        if movimientos.empty:
            st.info("Aún no hay movimientos registrados.")
        else:
            tipos = st.multiselect("Tipo de movimiento", ["Entrada", "Salida"], key="rep_mov_tipo")
            if tipos:
                movimientos = movimientos[movimientos["tipo"].isin(tipos)]
            if movimientos.empty:
                st.warning("Ningún movimiento cumple el filtro.")
            else:
                mostrar_tabla(movimientos, "tabla_reporte_movimientos")
                st.metric("Valor total movido", formato_pesos(movimientos["valor_movimiento"].sum()))
                csv_mov = movimientos.rename(columns=NOMBRES_COLUMNAS).to_csv(
                    index=False).encode("utf-8-sig")
                st.download_button("⬇️ Descargar movimientos (CSV)", csv_mov,
                                   file_name="movimientos_stockplanta.csv", mime="text/csv",
                                   key="descarga_movimientos")


# ---------------------------------------------------------------------------
# MÓDULO 6 - ACERCA DE
# ---------------------------------------------------------------------------
def pagina_acerca():
    st.title("ℹ️ Acerca de")
    st.markdown(f"**Autor:** {AUTOR}  \n**Proyecto:** actividad integradora de Ingeniería Industrial.")
    st.markdown("### Tecnologías")
    st.write("Python, Streamlit (interfaz), Pandas (tablas y cálculos) y Plotly (gráficos interactivos).")
    st.markdown("### Asistencia de inteligencia artificial")
    st.write("El código fue generado con apoyo de un asistente de IA (Claude, de Anthropic) a partir "
             "de un prompt maestro. El autor revisó el código y es responsable de comprenderlo y sustentarlo.")
    st.markdown("### Limitaciones")
    st.write("- Todos los datos son ficticios; no ingreses información personal ni empresarial real.\n"
             "- Los datos viven en `st.session_state`: **no son permanentes ni se comparten entre usuarios**; "
             "al recargar la página se restablecen.\n"
             "- No hay base de datos, usuarios ni autenticación.\n"
             "- El cálculo de reposición es un modelo simplificado de punto de reorden.")


# ---------------------------------------------------------------------------
# NAVEGACIÓN (menú lateral)
# ---------------------------------------------------------------------------
PAGINAS = {
    "🏠 Inicio": pagina_inicio,
    "📊 Dashboard": pagina_dashboard,
    "🗂️ Registros": pagina_registros,
    "⚙️ Operaciones": pagina_operaciones,
    "📑 Reportes": pagina_reportes,
    "ℹ️ Acerca de": pagina_acerca,
}


def principal():
    inicializar_sesion()
    with st.sidebar:
        st.markdown(f"## 📦 {NOMBRE_PORTAL}")
        st.caption("Control de inventarios · datos ficticios")
        seleccion = st.radio("Menú", list(PAGINAS.keys()), key="menu_principal")
        st.divider()
        confirmar_reinicio = st.checkbox("Confirmo restablecer los datos", key="confirmar_reinicio")
        if st.button("Restablecer datos de ejemplo", key="boton_reinicio"):
            if confirmar_reinicio:
                productos, movimientos = crear_datos_ejemplo()
                st.session_state["productos"] = productos
                st.session_state["movimientos"] = movimientos
                st.session_state["resultado_reposicion"] = None
                st.session_state["version_formulario"] += 1
                st.session_state["confirmar_reinicio"] = False
                guardar_mensaje("exito", "Datos de ejemplo restablecidos.")
                st.rerun()
            else:
                st.error("Marca la confirmación primero.")
    # Mensajes de éxito/error guardados antes de recargar la página
    mostrar_mensaje_pendiente()
    PAGINAS[seleccion]()


principal()
