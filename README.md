
-----

# 🌐 Network Admin Dashboard

**Una aplicación web contenerizada para la automatización, gestión y auditoría de redes Cisco.**

Este proyecto combina la potencia de **Ansible** para tareas masivas con la flexibilidad de **Python/Netmiko** para operaciones interactivas en tiempo real, todo presentado en una interfaz moderna y amigable construida con **Streamlit**.

-----

## 🚀 Características Principales

### 1\. 🔎 Buscador de MAC (ARP Lookup)

  * **Función:** Localiza la dirección física (MAC) de un dispositivo consultando la tabla ARP del Gateway.
  * **Tecnología:** Conexión SSH directa vía Netmiko.
  * **Uso:** Ideal para encontrar en qué VLAN se encuentra una IP desconocida rápidamente.

### 2\. 🔀 Gestión de VLANs (Switch Port Management)

  * **Modo Manual:** Consulta y cambia la VLAN de un puerto específico conociendo la IP del switch y la interfaz.
  * **Modo Automático (Rastreo):** Rastrea una dirección MAC a través de la topología (saltando entre switches vía CDP) hasta encontrar el puerto físico exacto (edge port) y permite cambiar la VLAN ahí mismo.

### 3\. 🚀 Auditoría Automatizada (Ansible)

  * **Core:** Ejecuta Playbooks de Ansible directamente desde la interfaz web.
  * **Recolección:** Obtiene inventario de hardware, estado de interfaces y direccionamiento IP de Switches y Routers.
  * **Procesamiento:** Genera archivos CSV estructurados que son importados automáticamente a una base de datos SQLite local.

### 4\. 📊 Base de Datos Histórica & Reportes

  * **Persistencia:** Almacena el historial de todas las auditorías realizadas.
  * **Gestión:** Visualiza tablas interactivas de interfaces físicas, SVIs y Routers.
  * **Mantenimiento:** Incluye función de **Borrado Seguro** (requiere contraseña de administrador) para purgar datos antiguos y optimizar la base de datos (`VACUUM`).

### 5\. 💻 Consola SQL

  * Herramienta avanzada para ejecutar consultas SQL personalizadas directamente sobre la base de datos de inventario.
  * **Ejemplo:**
    ```sql
    SELECT * FROM switches_interfaces WHERE Estado = 'connected'
    ```

-----

## 🛠️ Tecnologías

  * **Frontend:** Streamlit
  * **Backend:** Python 3.10
  * **Automatización:** Ansible (Network CLI)
  * **SSH Interactivo:** Netmiko
  * **Base de Datos:** SQLite3
  * **Infraestructura:** Docker & Docker Compose

-----

## 📂 Estructura del Proyecto

```text
network_app/
├── app/
│   ├── main.py              # Aplicación Web principal (Streamlit)
│   └── network_logic.py     # Lógica de rastreo MAC y cambios de VLAN
├── ansible_project/         # Entorno de Ansible
│   ├── outputs/             # Archivos CSV generados (temporal)
│   ├── host_vars/           # Variables y credenciales cifradas por host
│   ├── hosts                # Inventario de dispositivos (IPs y Alias)
│   ├── inventory.yml        # Grupos de inventario
│   ├── network_info.yml     # Playbook principal
│   └── ansible.cfg          # Configuración SSH (Paramiko)
├── data/                    # Volumen persistente (Base de Datos SQLite)
├── Dockerfile               # Definición de imagen del contenedor
├── docker-compose.yml       # Orquestación de servicios
└── requirements.txt         # Dependencias de Python
```

-----

## ⚡ Instalación y Despliegue

### 1\. Prerrequisitos

  * Tener **Docker Desktop** o **Docker Engine** instalado.
  * Conectividad de red a los equipos Cisco objetivo.

### 2\. Configurar Inventario y Credenciales

#### 2.1 Definir Hosts e IPs

Edita el archivo `ansible_project/hosts` con los alias y las direcciones IP de gestión de tus equipos reales:

```ini
[switches]
SW1 ansible_host=192.168.1.11
SW2 ansible_host=192.168.1.12
SW_CORE ansible_host=192.168.1.1
SWBR ansible_host=172.16.1.2

[routers]
R1 ansible_host=192.168.1.254
```

#### 2.2 Agrupar el Inventario

Edita el archivo `ansible_project/inventory.yml`. Usa los **mismos nombres (alias)** que asignaste en el archivo anterior. Esto es necesario para vincular correctamente las credenciales cifradas:

```yaml
[switches]
SW1
SW2
SWCORE
SWBR



[routers]
R1
```

#### 2.3 Gestión de Credenciales (Ansible Vault)

Las credenciales se almacenan de forma segura en `ansible_project/host_vars/`.

**Para editar un dispositivo existente (ej. SW1):**
Ejecuta el siguiente comando e introduce la contraseña del vault (`0507`):

```bash
ansible-vault edit ansible_project/host_vars/SW1.yml
```

El contenido debe seguir esta estructura:

```yaml
ansible_host: 192.168.1.11
ansible_user: cisco
ansible_password: cisco99
ansible_become: yes
ansible_become_password: cisco99
ansible_connection: network_cli
ansible_network_os: cisco.ios.ios
```

**Para crear credenciales para un nuevo dispositivo:**
Si agregaste un nuevo equipo en el paso 2.1, crea su archivo de variables cifrado.

> **Nota:** El nombre del archivo debe coincidir exactamente con el alias del host (ej. `SW_NUEVO.yml`).

```bash
ansible-vault create ansible_project/host_vars/SW_NUEVO.yml
```

Usa la misma estructura YAML mostrada arriba, ajustando los datos:

```yaml
ansible_host: 192.10.100.1
ansible_user: admin
ansible_password: admin123
ansible_become: yes
ansible_become_password: admin123
ansible_connection: network_cli
ansible_network_os: cisco.ios.ios
```

### 3\. Levantar el Contenedor

Una vez configurado el inventario, ejecuta en la terminal dentro de la carpeta raíz:

```bash
docker-compose up --build -d
```

### 4\. Acceder a la App

Abre tu navegador web y dirígete a:
👉 **http://localhost:8501**

#### Credenciales de Acceso Web:

| Rol | Usuario | Contraseña |
| :--- | :--- | :--- |
| **Admin** | `admin` | `admin123` |
| **User** | `hugo` | `cisco` |

-----

## 📖 Guía de Solución de Problemas

### Error: "Database is locked"

Si intentas borrar la base de datos y obtienes este error, significa que una operación anterior quedó pendiente.

  * **Solución:** Espera unos segundos o reinicia el contenedor:
    ```bash
    docker restart network_dashboard
    ```

### Error: "Decryption failed" (Ansible Vault)

Si al ejecutar una auditoría obtienes errores de descifrado:

  * **Causa:** La contraseña del vault proporcionada al ejecutar el playbook no es correcta o el archivo `.yml` no fue cifrado con la clave esperada.
  * **Verificación:** Asegúrate de que estás usando la clave `0507` (o la que hayas configurado) al editar los archivos.

### Error al conectar por SSH

Si ves errores de *key exchange* o *cipher mismatch*:

  * **Causa:** El proyecto usa `Paramiko` en `ansible.cfg` para compatibilidad con equipos Cisco legacy.
  * **Solución:** No cambies a `libssh` a menos que tus equipos sean modernos y soporten cifrados recientes.

### Permisos de Archivos CSV

Si obtienes errores de "Permission Denied":

  * **Solución:** Asegúrate de dar permisos de escritura a la carpeta de salida desde el host:
    ```bash
    chmod -R 777 ansible_project/outputs
    ```

-----

## 🔒 Notas de Seguridad

> **Advertencia:** Este dashboard está diseñado para entornos de **Laboratorio** o **Redes de Gestión Interna (OOB)**.

  * **Vault Password:** La contraseña `0507` es un ejemplo para este laboratorio. En producción, utiliza un archivo de contraseña protegido (`.vault_pass`) y no lo subas al repositorio.
  * No expongas el puerto `8501` a internet público sin agregar una capa de autenticación robusta adicional.
