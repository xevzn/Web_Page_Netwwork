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
│   ├── hosts                # Inventario de dispositivos (IPs)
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

### 2\. Configurar Inventario

Edita el archivo `ansible_project/hosts` con las direcciones IP de tus equipos reales:

```ini
[switches]
192.168.1.10
192.168.1.11

[routers]
192.168.1.254
```

### 3\. Levantar el Contenedor

Ejecuta el siguiente comando en la terminal dentro de la carpeta raíz del proyecto:

```bash
docker-compose up --build -d
```

### 4\. Acceder a la App

Abre tu navegador web y dirígete a:
👉 **http://localhost:8501**

#### Credenciales por defecto:

| Rol | Usuario | Contraseña |
| :--- | :--- | :--- |
| **Admin** | `admin` | `admin123` |
| **User** | `hugo` | `cisco` |

-----

## 📖 Guía de Solución de Problemas

### Error: "Database is locked"

Si intentas borrar la base de datos y obtienes este error, significa que una operación anterior (lectura o escritura) quedó pendiente.

  * **Solución:** Espera unos segundos o reinicia el contenedor:
    ```bash
    docker restart network_dashboard
    ```

### Error al conectar por SSH (Ansible)

Si ves errores de *key exchange* o *cipher mismatch*:

  * **Causa:** El proyecto está configurado para usar `Paramiko` en `ansible.cfg` para soportar equipos Cisco legacy (más antiguos).
  * **Solución:** No cambies a `libssh` a menos que estés seguro de que todos tus equipos soportan algoritmos de cifrado modernos.

### Permisos de Archivos CSV

Si obtienes errores de "Permission Denied" al ejecutar Ansible:

  * **Solución:** Asegúrate de que la carpeta `outputs` tenga permisos de escritura. Desde el host (Linux/Mac) ejecuta:
    ```bash
    chmod -R 777 ansible_project/outputs
    ```

-----

## 🔒 Notas de Seguridad

> **Advertencia:** Este dashboard está diseñado para entornos de **Laboratorio** o **Redes de Gestión Interna (OOB)**.

  * No expongas el puerto `8501` a internet público sin agregar una capa de autenticación robusta adicional (como un Proxy Reverso Nginx con SSL y Autenticación Básica u OAuth).
  * Las credenciales de red se manejan dentro del entorno del contenedor. Asegúrate de asegurar el host donde corre Docker.
