from netmiko import ConnectHandler
import re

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
# 1. FUNCIÓN PARA OBTENER INFO DE UN PUERTO (MODO MANUAL)
# ==========================================
def obtener_info_interfaz(switch_ip, port):
    """
    Conecta a un switch y obtiene la VLAN y estado de un puerto específico.
    Retorna: (diccionario_datos, mensaje_error)
    """
    device_params = {'host': switch_ip, **DEVICE_CREDENTIALS}
    
    try:
        with ConnectHandler(**device_params) as net_connect:
            net_connect.enable()
            
            # Verificamos si la interfaz existe consultando su info
            cmd = f"show interfaces {port} switchport"
            output = net_connect.send_command(cmd)
            
            # Detección de errores comunes de Cisco al pedir interfaz inexistente
            if "Invalid input" in output or "incomplete command" in output:
                return None, "La interfaz especificada no es válida o no existe."

            # Extraer VLAN de acceso
            vlan_match = re.search(r"Access Mode VLAN:\s*(\d+)", output)
            current_vlan = vlan_match.group(1) if vlan_match else "Trunk/Unknown"
            
            # Extraer estado (Up/Down) - Opcional, por si quieres mostrarlo
            status_cmd = f"show interfaces {port} status"
            status_out = net_connect.send_command(status_cmd)
            
            return {
                "switch_ip": switch_ip,
                "port": port,
                "current_vlan": current_vlan,
                "raw_status": status_out
            }, None

    except Exception as e:
        return None, f"Error de conexión: {str(e)}"

# ==========================================
# 2. FUNCIÓN DE RASTREO RECURSIVO (MODO AUTOMÁTICO)
# ==========================================
def buscar_mac_recursivo(device_ip, mac_address, visitados=None, log_callback=None):
    if visitados is None:
        visitados = set()

    if device_ip in visitados:
        return None
    visitados.add(device_ip)

    if log_callback:
        log_callback(f"🔎 Buscando en switch: {device_ip}...")

    device_params = {'host': device_ip, **DEVICE_CREDENTIALS}
    
    try:
        with ConnectHandler(**device_params) as net_connect:
            net_connect.enable()
            
            # A. Obtener tabla MAC completa (evitamos | include por problemas de Case Sensitive)
            mac_table_output = net_connect.send_command("show mac address-table")
            
            # B. Buscar la MAC en la salida (ignorando mayúsculas/minúsculas y puntos)
            mac_clean = mac_address.replace(".", "").lower()
            found_line = None
            
            for line in mac_table_output.splitlines():
                if mac_clean in line.replace(".", "").lower():
                    found_line = line
                    break
            
            if not found_line:
                if log_callback: log_callback(f"⚠️ La MAC no aparece en la tabla de {device_ip}.")
                return None

            # C. Analizar la línea encontrada
            # Buscamos patrones de puerto físico: Gi1/0/1, Fa0/1, etc.
            port_match = re.search(r"(Gi|Fa|Te|Eth|Po)[a-zA-Z-]*([0-9/]+)", found_line, re.IGNORECASE)
            
            if not port_match:
                # CASO ESPECIAL: Si es CPU, Self o Static, es el propio dispositivo
                if any(x in found_line for x in ["CPU", "Self", "STATIC", "Router"]):
                     if log_callback: log_callback(f"📍 La MAC pertenece a este mismo dispositivo ({device_ip}).")
                     return {
                        "switch_ip": device_ip,
                        "port": "CPU/Management",
                        "current_vlan": "N/A (SVI)",
                        "mac": mac_address
                    }
                return None
            
            port_full = port_match.group(0) # Ej: Fa1/0/48
            
            # D. Verificar vecinos (CDP) en ese puerto para ver si hay que saltar
            cdp_out = net_connect.send_command(f"show cdp neighbor {port_full} detail")
            
            neighbor_ip = None
            ip_match = re.search(r"IP address:\s*(\d+\.\d+\.\d+\.\d+)", cdp_out)
            if ip_match:
                neighbor_ip = ip_match.group(1)

            if neighbor_ip:
                if log_callback:
                    log_callback(f"➡ Salto detectado hacia {neighbor_ip} por puerto {port_full}")
                # LLAMADA RECURSIVA
                return buscar_mac_recursivo(neighbor_ip, mac_address, visitados, log_callback)
            else:
                # E. Es un host final conectado a este puerto
                vlan_out = net_connect.send_command(f"show interfaces {port_full} switchport")
                vlan_match = re.search(r"Access Mode VLAN:\s*(\d+)", vlan_out)
                current_vlan = vlan_match.group(1) if vlan_match else "Unknown"
                
                return {
                    "switch_ip": device_ip,
                    "port": port_full,
                    "current_vlan": current_vlan,
                    "mac": mac_address
                }

    except Exception as e:
        if log_callback:
            log_callback(f"❌ Error conectando a {device_ip}: {str(e)}")
        return None

# ==========================================
# 3. FUNCIÓN PARA APLICAR CAMBIO DE VLAN
# ==========================================
def aplicar_cambio_vlan(switch_ip, port, new_vlan):
    """Aplica el cambio de VLAN"""
    # Protección: No cambiar VLAN si el puerto es de gestión
    if any(x in port for x in ["CPU", "Management", "Vlan"]):
        return False, "No se puede cambiar VLAN a una interfaz lógica/CPU."

    device_params = {'host': switch_ip, **DEVICE_CREDENTIALS}
    config_commands = [
        f"interface {port}",
        f"switchport access vlan {new_vlan}",
        "exit"
    ]
    try:
        with ConnectHandler(**device_params) as net_connect:
            net_connect.enable()
            output = net_connect.send_config_set(config_commands)
            net_connect.send_command("write memory")
            return True, output
    except Exception as e:
        return False, str(e)
