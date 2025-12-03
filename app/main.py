import streamlit as st
import pandas as pd
import sqlite3
import subprocess
import os
import re
from network_logic import buscar_mac_recursivo, aplicar_cambio_vlan, obtener_info_interfaz, DEVICE_CREDENTIALS
from netmiko import ConnectHandler

st.set_page_config(page_title="Network Admin Dashboard", layout="wide")

# ==========================================
# FUNCIONES DB
# ==========================================
def get_db():
    return sqlite3.connect('data/network.db', timeout=15)

def limpiar_db():
    try:
        conn = get_db()
        cursor = conn.cursor()
        for t in ["switches_interfaces", "svi_interfaces", "routers_interfaces"]:
            try: cursor.execute(f"DROP TABLE IF EXISTS {t}")
            except: pass
        conn.commit(); conn.close()
        
        c2 = get_db(); c2.isolation_level = None; c2.execute("VACUUM"); c2.close()
        return True, "Base de datos reiniciada."
    except Exception as e: return False, str(e)

def cargar_csv(archivo, tabla):
    """
    Carga CSV delimitado por punto y coma (;)
    """
    if not os.path.exists(archivo): return False, "No existe"
    try:
        # LEEMOS CON DELIMITADOR ;
        df = pd.read_csv(archivo, sep=';', on_bad_lines='skip')
        
        if df.empty: return False, "Vacío"
        
        # Limpieza de nombres de columnas (quitar espacios)
        df.columns = df.columns.str.strip()
        
        conn = get_db()
        df.to_sql(tabla, conn, if_exists='append', index=False)
        conn.close()
        return True, f"OK ({len(df)} regs)"
    except Exception as e: return False, str(e)

# ==========================================
# LOGIN
# ==========================================
if 'auth' not in st.session_state: st.session_state.auth = False
def check_login(u, p):
    return u in ["admin", "hugo"] and ((u=="admin" and p=="admin123") or (u=="hugo" and p=="cisco"))

if not st.session_state.auth:
    st.title("🔒 Login"); u = st.text_input("User"); p = st.text_input("Pass", type="password")
    if st.button("Entrar"):
        if check_login(u, p): 
            st.session_state.auth=True; st.session_state.user=u; st.rerun()
        else: st.error("Error")
    st.stop()

# ==========================================
# MENÚ
# ==========================================
st.sidebar.title("Menú"); st.sidebar.caption(f"User: {st.session_state.user}")
opt = st.sidebar.radio("Ir a:", ["1. Mac Address", "2. VLANs", "3. Ansible Audit", "4. Reportes DB", "5. Consola SQL"])
if st.sidebar.button("Salir"): st.session_state.auth=False; st.rerun()

# --- OPCIÓN 1: MAC (MEJORADA) ---
if opt.startswith("1"):
    st.header("🔎 Buscar MAC")
    c1, c2 = st.columns(2)
    with c1: ip = st.text_input("IP Objetivo:")
    with c2: gw = st.text_input("Gateway:", "192.168.1.1")
    if st.button("Buscar"):
        if not ip: st.warning("Ingrese IP")
        else:
            with st.spinner("Consultando ARP..."):
                try:
                    # Sobrescribimos el host para usar el Gateway especificado
                    device_params = {**DEVICE_CREDENTIALS, 'host': gw}
                    with ConnectHandler(**device_params) as ssh:
                        ssh.enable(); out = ssh.send_command(f"show ip arp {ip}")
                        
                        # Regex para MAC y para la interfaz (Vlan)
                        m_mac = re.search(r"([0-9a-fA-F]{4}\.[0-9a-fA-F]{4}\.[0-9a-fA-F]{4})", out)
                        m_int = re.search(r"(Vlan\d+|GigabitEthernet\S+|FastEthernet\S+)", out)
                        
                        if m_mac: 
                            st.success(f"✅ MAC Encontrada: **{m_mac.group(1)}**")
                            if m_int:
                                st.info(f"📍 Detectada en interfaz del Gateway: **{m_int.group(1)}**")
                        else: 
                            st.warning("No encontrada."); st.code(out)
                except Exception as e: st.error(f"Error: {e}")

# --- OPCIÓN 2: VLANS (MEJORADA) ---
elif opt.startswith("2"):
    st.header("🔀 VLANs"); t1,t2 = st.tabs(["Manual","Auto"])
    with t1:
        c1, c2 = st.columns(2)
        sw = c1.text_input("Switch IP:", "192.168.1.1", key="m_s")
        pt = c2.text_input("Puerto (Fa0/1):", key="m_p")
        if st.button("Ver Info"): 
            with st.spinner("..."):
                d,e = obtener_info_interfaz(sw,pt)
                if e: st.error(e)
                else: st.session_state.inf=d; st.success("OK")
        if 'inf' in st.session_state:
            st.info(f"VLAN Actual: **{st.session_state.inf['current_vlan']}**")
            nv = st.text_input("Nueva VLAN:", key="nv1")
            if st.button("Aplicar"): 
                ok, msg = aplicar_cambio_vlan(st.session_state.inf['switch_ip'], st.session_state.inf['port'], nv)
                if ok: st.success("Hecho!"); del st.session_state.inf
                else: st.error(msg)
    with t2:
        mac = st.text_input("MAC Address:")
        sw0 = st.text_input("Switch Inicial:", "192.168.1.1", key="a_s")
        if st.button("Rastrear"):
            log = st.empty()
            with st.spinner("Rastreando..."):
                # Se especifica log_callback para evitar errores de argumentos
                res = buscar_mac_recursivo(sw0, mac, log_callback=lambda x: log.text(x))
                if res: 
                    st.session_state.ta=res; 
                    st.success("Dispositivo Encontrado")
                else: st.error("No encontrado")
        
        if 'ta' in st.session_state:
            st.divider()
            st.markdown("### 🎯 Resultado")
            col_res1, col_res2 = st.columns(2)
            with col_res1:
                st.write(f"**Switch:** {st.session_state.ta['switch_ip']}")
                st.write(f"**Puerto:** {st.session_state.ta['port']}")
            with col_res2:
                # Mostramos la VLAN actual de forma destacada
                st.metric("VLAN Actual", st.session_state.ta.get('current_vlan', 'Desc.'))
            
            st.divider()
            nv2 = st.text_input("Nueva VLAN a asignar:", key="nv2")
            if st.button("Aplicar Cambio"): 
                with st.spinner("Aplicando..."):
                    ok, msg = aplicar_cambio_vlan(st.session_state.ta['switch_ip'], st.session_state.ta['port'], nv2)
                    if ok: 
                        st.balloons()
                        st.success(f"✅ ¡Cambio exitoso a VLAN {nv2}!")
                        del st.session_state.ta
                    else: st.error(msg)

# --- OPCIÓN 3: ANSIBLE ---
elif opt.startswith("3"):
    st.header("🚀 Auditoría"); vp = st.text_input("Vault Pass:", type="password")
    if st.button("Ejecutar"):
        subprocess.run("rm -rf ansible_project/outputs", shell=True)
        with open("ansible_project/vault_pass.txt","w") as f: f.write(vp)
        env = os.environ.copy(); env["ANSIBLE_CONFIG"]="ansible.cfg"; env["ANSIBLE_HOST_KEY_CHECKING"]="False"
        
        with st.spinner("Ejecutando Ansible..."):
            res = subprocess.run(["ansible-playbook","-i","hosts","network_info.yml","--vault-password-file","vault_pass.txt"], 
                                 cwd="ansible_project", env=env, capture_output=True, text=True)
        
        path = "ansible_project/outputs"
        r1 = cargar_csv(f"{path}/switches_interfaces.csv", "switches_interfaces")
        r2 = cargar_csv(f"{path}/switches_svi.csv", "svi_interfaces")
        r3 = cargar_csv(f"{path}/routers_interfaces.csv", "routers_interfaces")
        
        st.success("Fin.")
        st.write(f"Switches: {r1[1]} | SVI: {r2[1]} | Routers: {r3[1]}")
        with st.expander("Logs"): st.code(res.stdout + res.stderr)

# --- OPCIÓN 4: DATOS ---
elif opt.startswith("4"):
    st.header("📊 Datos"); c1,c2 = st.columns([4,1])
    if c2.button("🗑️ Borrar Todo", type="primary"): st.session_state.confirm_del = True
    
    if st.session_state.get('confirm_del'):
        st.warning("⚠️ SE BORRARÁ EL HISTORIAL.")
        pass_del = st.text_input("Confirme contraseña:", type="password")
        if st.button("CONFIRMAR BORRADO"):
            if check_login(st.session_state.user, pass_del):
                ok, m = limpiar_db()
                if ok: st.success(m); st.session_state.confirm_del = False; st.rerun()
                else: st.error(m)
            else: st.error("Contraseña incorrecta")
            
    conn = get_db()
    st.subheader("Switches Físicos"); 
    try: st.dataframe(pd.read_sql("SELECT * FROM switches_interfaces", conn), use_container_width=True)
    except: st.info("Sin datos")
    st.subheader("SVI"); 
    try: st.dataframe(pd.read_sql("SELECT * FROM svi_interfaces", conn), use_container_width=True)
    except: st.info("Sin datos")
    st.subheader("Routers"); 
    try: st.dataframe(pd.read_sql("SELECT * FROM routers_interfaces", conn), use_container_width=True)
    except: st.info("Sin datos")
    conn.close()

# --- OPCIÓN 5: CONSOLA SQL (NUEVA) ---
elif opt.startswith("5"):
    st.header("💻 Consola SQL")
    st.info("Ejecuta consultas personalizadas sobre la base de datos.")

    c1, c2 = st.columns([3, 1])
    
    with c1:
        # Área de texto para la query
        query_default = "SELECT * FROM switches_interfaces WHERE Estado = 'connected';"
        query = st.text_area("Consulta SQL:", value=query_default, height=150)
        
        if st.button("Ejecutar Consulta", type="primary"):
            try:
                conn = get_db()
                df_result = pd.read_sql_query(query, conn)
                conn.close()
                
                st.success(f"✅ Consulta exitosa. Filas encontradas: {len(df_result)}")
                st.dataframe(df_result, use_container_width=True)
            except Exception as e:
                st.error(f"❌ Error en la consulta: {e}")

    with c2:
        st.markdown("**Tablas disponibles:**")
        st.code("switches_interfaces\nsvi_interfaces\nrouters_interfaces")
        st.markdown("**Ejemplos:**")
        st.caption("Ver puertos conectados:")
        st.code("SELECT * FROM switches_interfaces WHERE Estado = 'connected'")
        st.caption("Contar puertos por VLAN:")
        st.code("SELECT VLAN, COUNT(*) FROM switches_interfaces GROUP BY VLAN")
