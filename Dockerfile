# 1. Base image: small official Python image
FROM python:3.12-slim

# 2. Environment settings
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DB_PATH=/data/store.db

# 3. Work inside /app
WORKDIR /app

# 4. Install dependencies first (so Docker can cache this layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy the application code
COPY . .

# 6. Folder where the SQLite database lives (mounted as a volume)
RUN mkdir -p /data

# 7. Document the port and start the production server
EXPOSE 5000
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "app:app"]
