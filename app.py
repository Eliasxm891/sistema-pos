import streamlit as st
import sqlite3
import json
from datetime import datetime
import pandas as pd

# Configuración de la página
st.set_page_config(
    page_title="Sistema POS Moderno",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded"
)

class SistemaPOS:
    def __init__(self):
        self.db_name = "inventario_ventas.db"
        self.setup_database()
        
    def setup_database(self):
        """Configurar base de datos"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            precio_dolar REAL NOT NULL,
            precio_bsf REAL NOT NULL,
            tipo TEXT NOT NULL,
            codigo_barras TEXT UNIQUE,
            stock_actual INTEGER NOT NULL,
            stock_inicial INTEGER NOT NULL,
            vendidos INTEGER DEFAULT 0
        )
        """)
        
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL,
            total_dolar REAL NOT NULL,
            total_bsf REAL NOT NULL,
            tipo_pago TEXT NOT NULL,
            productos TEXT NOT NULL
        )
        """)
        
        conn.commit()
        conn.close()

    def main(self):
        # Sidebar para configuración
        with st.sidebar:
            st.title("⚙️ Configuración")
            
            # Tasa de cambio
            tasa_cambio = st.number_input(
                "💱 Tasa USD → VES",
                min_value=1.0,
                value=40.0,
                step=1.0,
                key="tasa_cambio"
            )
            
            st.markdown("---")
            st.markdown("### 📊 Estadísticas Rápidas")
            
            # Mostrar estadísticas
            stats = self.obtener_estadisticas()
            st.metric("📦 Total Productos", stats['total_productos'])
            st.metric("💰 Valor Inventario", f"${stats['valor_inventario']:.2f}")
            st.metric("📈 Ventas Hoy", stats['ventas_hoy'])
            
        # Tabs principales
        tab1, tab2, tab3 = st.tabs(["📦 Inventario", "💰 Ventas", "📊 Reportes"])
        
        with tab1:
            self.mostrar_inventario(tasa_cambio)
            
        with tab2:
            self.mostrar_ventas(tasa_cambio)
            
        with tab3:
            self.mostrar_reportes()

    def mostrar_inventario(self, tasa_cambio):
        st.header("📦 Gestión de Inventario")
        
        # Formulario para agregar producto
        with st.expander("➕ Agregar Nuevo Producto", expanded=False):
            with st.form("agregar_producto"):
                col1, col2 = st.columns(2)
                
                with col1:
                    nombre = st.text_input("Nombre del Producto")
                    precio_usd = st.number_input("Precio en USD", min_value=0.0, step=0.1)
                    tipo = st.text_input("Tipo/Categoría")
                    
                with col2:
                    stock = st.number_input("Stock Inicial", min_value=0, step=1)
                    codigo_barras = st.text_input("Código de Barras (opcional)")
                    
                if st.form_submit_button("💾 Guardar Producto"):
                    if nombre and precio_usd > 0 and stock >= 0:
                        self.agregar_producto(nombre, precio_usd, tasa_cambio, tipo, codigo_barras, stock)
                        st.success("✅ Producto agregado correctamente!")
                        st.rerun()
                    else:
                        st.error("❌ Complete todos los campos obligatorios")
        
        # Lista de productos
        st.subheader("📋 Productos en Inventario")
        
        # Filtros
        col1, col2 = st.columns(2)
        with col1:
            filtro_nombre = st.text_input("🔍 Filtrar por nombre")
        with col2:
            tipos = self.obtener_tipos()
            filtro_tipo = st.selectbox("Filtrar por tipo", ["Todos"] + tipos)
        
        # Mostrar productos en tabla
        productos_df = self.obtener_productos(filtro_nombre, filtro_tipo)
        
        if not productos_df.empty:
            # Formatear precios
            productos_df['Precio USD'] = productos_df['Precio USD'].apply(lambda x: f"${x:.2f}")
            productos_df['Precio VES'] = productos_df['Precio VES'].apply(lambda x: f"{x:.2f}")
            
            st.dataframe(
                productos_df,
                use_container_width=True,
                hide_index=True
            )
            
            # Estadísticas
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Total Productos", len(productos_df))
            with col2:
                st.metric("Productos con Stock", len(productos_df[productos_df['Stock'] > 0]))
            with col3:
                st.metric("Productos Agotados", len(productos_df[productos_df['Stock'] == 0]))
            with col4:
                valor_total = productos_df['Valor USD'].sum()
                st.metric("Valor Total Inventario", f"${valor_total:.2f}")
                
        else:
            st.info("📭 No hay productos en el inventario")

    def mostrar_ventas(self, tasa_cambio):
        st.header("💰 Punto de Ventas")
        
        # Inicializar carrito en session state
        if 'carrito' not in st.session_state:
            st.session_state.carrito = []
        
        # Búsqueda de productos
        col1, col2 = st.columns([3, 1])
        with col1:
            busqueda = st.text_input("🔍 Buscar producto por nombre o código", key="busqueda_venta")
        with col2:
            if st.button("🔎 Buscar", use_container_width=True):
                if busqueda:
                    producto = self.buscar_producto(busqueda)
                    if producto:
                        # Agregar al carrito
                        if producto[6] > 0:  # Verificar stock
                            st.session_state.carrito.append({
                                'id': producto[0],
                                'nombre': producto[1],
                                'precio_usd': producto[2],
                                'precio_bsf': producto[3],
                                'stock': producto[6]
                            })
                            st.success(f"✅ {producto[1]} agregado al carrito!")
                            st.rerun()
                        else:
                            st.error("❌ Producto sin stock")
                    else:
                        st.error("❌ Producto no encontrado")
        
        # Carrito de compras
        st.subheader("🛒 Carrito de Compras")
        
        if st.session_state.carrito:
            # Mostrar items del carrito
            carrito_df = pd.DataFrame(st.session_state.carrito)
            
            # Calcular totales
            total_usd = carrito_df['precio_usd'].sum()
            total_bsf = carrito_df['precio_bsf'].sum()
            
            # Mostrar tabla del carrito
            carrito_display = carrito_df[['nombre', 'precio_usd', 'precio_bsf']].copy()
            carrito_display['precio_usd'] = carrito_display['precio_usd'].apply(lambda x: f"${x:.2f}")
            carrito_display['precio_bsf'] = carrito_display['precio_bsf'].apply(lambda x: f"{x:.2f}")
            carrito_display.columns = ['Producto', 'Precio USD', 'Precio VES']
            
            st.dataframe(carrito_display, use_container_width=True, hide_index=True)
            
            # Totales y método de pago
            col1, col2 = st.columns(2)
            
            with col1:
                st.metric("💵 Total USD", f"${total_usd:.2f}")
                st.metric("🇻🇪 Total VES", f"{total_bsf:.2f}")
                
            with col2:
                metodo_pago = st.selectbox(
                    "💳 Método de Pago",
                    ["Efectivo USD", "Efectivo VES", "PagoMóvil", "Transferencia", "Punto de Venta"]
                )
            
            # Botones de acción
            col1, col2, col3 = st.columns(3)
            
            with col1:
                if st.button("🔄 Limpiar Carrito", use_container_width=True):
                    st.session_state.carrito = []
                    st.rerun()
                    
            with col2:
                if st.button("📋 Ver Productos", use_container_width=True):
                    # Mostrar todos los productos disponibles
                    productos = self.obtener_productos("", "Todos")
                    st.dataframe(productos, use_container_width=True, hide_index=True)
                    
            with col3:
                if st.button("🧾 Facturar Venta", type="primary", use_container_width=True):
                    if self.procesar_venta(st.session_state.carrito, total_usd, total_bsf, metodo_pago):
                        st.success("✅ Venta procesada exitosamente!")
                        st.session_state.carrito = []
                        st.rerun()
                    else:
                        st.error("❌ Error al procesar la venta")
        else:
            st.info("🛒 El carrito está vacío. Agregue productos para comenzar.")

    def mostrar_reportes(self):
        st.header("📊 Reportes y Análisis")
        
        # Selector de reportes
        reporte_tipo = st.selectbox(
            "Seleccionar Reporte",
            ["Ventas del Día", "Productos Más Vendidos", "Inventario Bajo Stock", "Historial de Ventas"]
        )
        
        if reporte_tipo == "Ventas del Día":
            self.mostrar_ventas_dia()
        elif reporte_tipo == "Productos Más Vendidos":
            self.mostrar_productos_populares()
        elif reporte_tipo == "Inventario Bajo Stock":
            self.mostrar_inventario_bajo()
        elif reporte_tipo == "Historial de Ventas":
            self.mostrar_historial_ventas()

    # Métodos de base de datos
    def agregar_producto(self, nombre, precio_usd, tasa_cambio, tipo, codigo_barras, stock):
        precio_bsf = precio_usd * tasa_cambio
        codigo = codigo_barras or f"COD{datetime.now().strftime('%H%M%S')}"
        
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO productos (nombre, precio_dolar, precio_bsf, tipo, codigo_barras, stock_actual, stock_inicial)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (nombre, precio_usd, precio_bsf, tipo, codigo, stock, stock))
        conn.commit()
        conn.close()

    def obtener_productos(self, filtro_nombre="", filtro_tipo="Todos"):
        conn = sqlite3.connect(self.db_name)
        
        if filtro_tipo == "Todos":
            query = "SELECT * FROM productos WHERE nombre LIKE ?"
            params = (f"%{filtro_nombre}%",)
        else:
            query = "SELECT * FROM productos WHERE nombre LIKE ? AND tipo = ?"
            params = (f"%{filtro_nombre}%", filtro_tipo)
            
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        
        if not df.empty:
            df = df[['id', 'nombre', 'precio_dolar', 'precio_bsf', 'tipo', 'stock_actual', 'vendidos']]
            df.columns = ['ID', 'Nombre', 'Precio USD', 'Precio VES', 'Tipo', 'Stock', 'Vendidos']
            df['Valor USD'] = df['Precio USD'] * df['Stock']
        else:
            df = pd.DataFrame()
            
        return df

    def obtener_tipos(self):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT tipo FROM productos")
        tipos = [row[0] for row in cursor.fetchall()]
        conn.close()
        return tipos

    def buscar_producto(self, busqueda):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM productos WHERE nombre LIKE ? OR codigo_barras = ?", 
                      (f"%{busqueda}%", busqueda))
        producto = cursor.fetchone()
        conn.close()
        return producto

    def procesar_venta(self, carrito, total_usd, total_bsf, metodo_pago):
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            # Actualizar stock y contadores
            for item in carrito:
                cursor.execute(
                    "UPDATE productos SET stock_actual = stock_actual - 1, vendidos = vendidos + 1 WHERE id = ?",
                    (item['id'],)
                )
            
            # Registrar venta
            productos_json = json.dumps([item['nombre'] for item in carrito])
            cursor.execute("""
            INSERT INTO ventas (fecha, total_dolar, total_bsf, tipo_pago, productos)
            VALUES (?, ?, ?, ?, ?)
            """, (datetime.now().isoformat(), total_usd, total_bsf, metodo_pago, productos_json))
            
            conn.commit()
            conn.close()
            return True
        except:
            return False

    def obtener_estadisticas(self):
        conn = sqlite3.connect(self.db_name)
        
        # Total productos
        total_productos = pd.read_sql_query("SELECT COUNT(*) as total FROM productos", conn).iloc[0]['total']
        
        # Valor inventario
        valor_inventario = pd.read_sql_query(
            "SELECT SUM(precio_dolar * stock_actual) as valor FROM productos", 
            conn
        ).iloc[0]['valor'] or 0
        
        # Ventas hoy
        hoy = datetime.now().strftime('%Y-%m-%d')
        ventas_hoy = pd.read_sql_query(
            "SELECT COUNT(*) as ventas FROM ventas WHERE date(fecha) = date(?)", 
            conn, params=[hoy]
        ).iloc[0]['ventas']
        
        conn.close()
        
        return {
            'total_productos': total_productos,
            'valor_inventario': valor_inventario,
            'ventas_hoy': ventas_hoy
        }

    def mostrar_ventas_dia(self):
        hoy = datetime.now().strftime('%Y-%m-%d')
        conn = sqlite3.connect(self.db_name)
        ventas_hoy = pd.read_sql_query(
            "SELECT * FROM ventas WHERE date(fecha) = date(?) ORDER BY fecha DESC", 
            conn, params=[hoy]
        )
        conn.close()
        
        if not ventas_hoy.empty:
            st.subheader(f"📈 Ventas de Hoy ({hoy})")
            ventas_hoy['fecha'] = pd.to_datetime(ventas_hoy['fecha']).dt.strftime('%H:%M')
            ventas_hoy = ventas_hoy[['fecha', 'total_dolar', 'total_bsf', 'tipo_pago']]
            ventas_hoy.columns = ['Hora', 'Total USD', 'Total VES', 'Método Pago']
            ventas_hoy['Total USD'] = ventas_hoy['Total USD'].apply(lambda x: f"${x:.2f}")
            ventas_hoy['Total VES'] = ventas_hoy['Total VES'].apply(lambda x: f"{x:.2f}")
            
            st.dataframe(ventas_hoy, use_container_width=True, hide_index=True)
            
            # Métricas
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total Ventas", len(ventas_hoy))
            with col2:
                total_usd = sum(float(x.replace('$', '')) for x in ventas_hoy['Total USD'])
                st.metric("Ingreso Total USD", f"${total_usd:.2f}")
            with col3:
                st.metric("Venta Promedio", f"${total_usd/len(ventas_hoy):.2f}")
        else:
            st.info("📭 No hay ventas registradas hoy")

    def mostrar_productos_populares(self):
        conn = sqlite3.connect(self.db_name)
        productos_populares = pd.read_sql_query(
            "SELECT nombre, vendidos, precio_dolar FROM productos WHERE vendidos > 0 ORDER BY vendidos DESC LIMIT 10", 
            conn
        )
        conn.close()
        
        if not productos_populares.empty:
            st.subheader("🏆 Productos Más Vendidos")
            productos_populares['Ingreso USD'] = productos_populares['vendidos'] * productos_populares['precio_dolar']
            productos_populares = productos_populares[['nombre', 'vendidos', 'Ingreso USD']]
            productos_populares.columns = ['Producto', 'Unidades Vendidas', 'Ingreso Total USD']
            productos_populares['Ingreso Total USD'] = productos_populares['Ingreso Total USD'].apply(lambda x: f"${x:.2f}")
            
            st.dataframe(productos_populares, use_container_width=True, hide_index=True)
        else:
            st.info("📭 No hay datos de productos vendidos")

    def mostrar_inventario_bajo(self):
        conn = sqlite3.connect(self.db_name)
        inventario_bajo = pd.read_sql_query(
            "SELECT nombre, stock_actual, precio_dolar FROM productos WHERE stock_actual < 10 ORDER BY stock_actual ASC", 
            conn
        )
        conn.close()
        
        if not inventario_bajo.empty:
            st.subheader("⚠️ Productos con Stock Bajo (< 10 unidades)")
            inventario_bajo = inventario_bajo[['nombre', 'stock_actual', 'precio_dolar']]
            inventario_bajo.columns = ['Producto', 'Stock Actual', 'Precio USD']
            inventario_bajo['Precio USD'] = inventario_bajo['Precio USD'].apply(lambda x: f"${x:.2f}")
            
            st.dataframe(inventario_bajo, use_container_width=True, hide_index=True)
        else:
            st.success("✅ Todo el inventario tiene stock suficiente")

    def mostrar_historial_ventas(self):
        conn = sqlite3.connect(self.db_name)
        historial = pd.read_sql_query(
            "SELECT * FROM ventas ORDER BY fecha DESC LIMIT 50", 
            conn
        )
        conn.close()
        
        if not historial.empty:
            st.subheader("📋 Historial de Ventas (Últimas 50)")
            historial['fecha'] = pd.to_datetime(historial['fecha']).dt.strftime('%Y-%m-%d %H:%M')
            historial = historial[['fecha', 'total_dolar', 'total_bsf', 'tipo_pago']]
            historial.columns = ['Fecha', 'Total USD', 'Total VES', 'Método Pago']
            historial['Total USD'] = historial['Total USD'].apply(lambda x: f"${x:.2f}")
            historial['Total VES'] = historial['Total VES'].apply(lambda x: f"{x:.2f}")
            
            st.dataframe(historial, use_container_width=True, hide_index=True)
        else:
            st.info("📭 No hay historial de ventas")

# Ejecutar la aplicación
if __name__ == "__main__":
    app = SistemaPOS()
    app.main()