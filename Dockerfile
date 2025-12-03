FROM python:3.10-slim

# Instalar herramientas de sistema necesarias
# NOTA: Se usa 'media-types' en lugar de 'mime-support' para compatibilidad con Debian reciente
RUN apt-get update && apt-get install -y \
    sshpass \
    iputils-ping \
    gcc \
    libffi-dev \
    media-types \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copiar el archivo de requerimientos e instalar dependencias de Python
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Instalar la colección de Cisco para Ansible
RUN ansible-galaxy collection install cisco.ios

# Copiar el resto del código de la aplicación
COPY . .

# Exponer el puerto de Streamlit
EXPOSE 8501

# Comando de inicio
CMD ["streamlit", "run", "app/main.py", "--server.address=0.0.0.0"]
