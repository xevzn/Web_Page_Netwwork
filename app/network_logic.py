from netmiko import ConnectHandler
import re
import time  # <--- NECESARIO PARA EL SLEEP

# ==========================================
# CONFIGURACIÓN Y CREDENCIALES
# ==========================================
DEVICE_CREDENTIALS = {
    'username': 'cisco',
    'password': 'cisco99',
    'device_type': 'cisco_ios',
    'secret': 'cisco'
}

# ==========================================
# 1. FUNCIÓN PARA OBTENER INFO DE UN PUERTO
# ==========================================
def obtener_info_interfaz(switch_ip, port):
    """
    Conecta a un switch y obtiene la VLAN y estado de un puerto específico.
    """
    device_params = {'host': switch_ip, **DEVICE_CREDENTIALS}
    
    try:
        with ConnectHandler(**device_params) as net_connect:
            net_connect.enable()
            
            # Verificamos si la interfaz existe
            cmd = f"show interfaces {port} switchport"
            output = net_connect.send_command(cmd)
            
            if "Invalid input" in output or "incomplete command" in output:
                return None, "Interfaz inválida."

            # Extraer VLAN
            vlan_match = re.search(r"Access Mode VLAN:\s*(\d+)", output)
            current_vlan = vlan_match.group(1) if vlan_match else "Trunk/Unknown"
            
            return {
                "switch_ip": switch_ip,
                "port": port,
                "current_vlan": current_vlan
            }, None

    except Exception as e:
        return None, f"Error: {str(e)}"

# ==========================================
# 2. FUNCIÓN DE RASTREO RECURSIVO
# ==========================================
def buscar_mac_recursivo(device_ip, mac_address, visitados=None, log_callback=None):
    if visitados is None:
        visitados = set()

    if device_ip in visitados:
        return None
    visitados.add(device_ip)

    if log_callback:
        log_callback(f"🔎 Buscando en: {device_ip}...")

    device_params = {'host': device_ip, **DEVICE_CREDENTIALS}
    
    try:
        with ConnectHandler(**device_params) as net_connect:
            net_connect.enable()
            
            # A. Obtener tabla MAC
            mac_table = net_connect.send_command("show mac address-table")
            
            # B. Buscar MAC
            mac_clean = mac_address.replace(".", "").lower()
            found_line = None
            
            for line in mac_table.splitlines():
                if mac_clean in line.replace(".", "").lower():
                    found_line = line
                    break
            
            if not found_line:
                if log_callback: log_callback(f"⚠️ No está en {device_ip}.")
                return None

            # C. Analizar puerto
            port_match = re.search(r"(Gi|Fa|Te|Eth|Po)[a-zA-Z-]*([0-9/]+)", found_line, re.IGNORECASE)
            
            if not port_match:
                # Si es CPU/Self
                if any(x in found_line for x in ["CPU", "Self", "STATIC", "Router"]):
                     if log_callback: log_callback(f"📍 Es este dispositivo ({device_ip}).")
                     return {
                        "switch_ip": device_ip,
                        "port": "CPU",
                        "current_vlan": "N/A",
                        "mac": mac_address
                    }
                return None
            
            port_full = port_match.group(0)
            
            # D. Verificar vecino CDP (Salto)
            cdp_out = net_connect.send_command(f"show cdp neighbor {port_full} detail")
            ip_match = re.search(r"IP address:\s*(\d+\.\d+\.\d+\.\d+)", cdp_out)
            
            if ip_match:
                neighbor_ip = ip_match.group(1)
                if log_callback:
                    log_callback(f"➡ Saltando a {neighbor_ip} (vía {port_full})")
                return buscar_mac_recursivo(neighbor_ip, mac_address, visitados, log_callback)
            else:
                # E. Host final encontrado
                vlan_out = net_connect.send_command(f"show interfaces {port_full} switchport")
                v_match = re.search(r"Access Mode VLAN:\s*(\d+)", vlan_out)
                vl = v_match.group(1) if v_match else "??"
                
                return {
                    "switch_ip": device_ip,
                    "port": port_full,
                    "current_vlan": vl,
                    "mac": mac_address
                }

    except Exception as e:
        if log_callback: log_callback(f"❌ Error en {device_ip}: {e}")
        return None

# ==========================================
# 3. CAMBIO DE VLAN CON REINICIO REAL
# ==========================================
def aplicar_cambio_vlan(switch_ip, port, new_vlan):
    """
    Cambia la VLAN, apaga el puerto, ESPERA 3 SEGUNDOS y lo enciende.
    """
    if any(x in port for x in ["CPU", "Management", "Vlan"]):
        return False, "No se puede configurar este puerto."

    device_params = {'host': switch_ip, **DEVICE_CREDENTIALS}
    
    try:
        with ConnectHandler(**device_params) as net_connect:
            net_connect.enable()
            
            # 1. Configurar VLAN y APAGAR
            print(f"Configurando {port} en VLAN {new_vlan} y apagando...")
            cmds_down = [
                f"interface {port}",
                f"switchport access vlan {new_vlan}",
                "shutdown"
            ]
            net_connect.send_config_set(cmds_down)
            
            # 2. PAUSA OBLIGATORIA (Simula comportamiento humano)
            # Esto permite que la tarjeta de red pierda el enlace físico
            time.sleep(3)
            
            # 3. ENCENDER
            print(f"Encendiendo {port}...")
            cmds_up = [
                f"interface {port}",
                "no shutdown"
            ]
            net_connect.send_config_set(cmds_up)
            
            # Guardar
            net_connect.send_command("write memory")
            return True, "Configuración aplicada y puerto reiniciado correctamente."
            
    except Exception as e:
        return False, str(e)
