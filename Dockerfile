FROM python:3.9-slim

# Vytvoření pracovního adresáře
WORKDIR /app

# Instalace závislostí
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Vytvoření adresáře pro logy
RUN mkdir -p /app/logs

# Kopírování zdrojového kódu
COPY src/ .

# Spuštění aplikace
CMD ["python", "main.py"] 