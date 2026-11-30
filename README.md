# Tindahan Stock Tracker (Sari-Sari Store)

A Flask + SQLite web app where the store owner (admin) and staff track stock:
products, sold/restock entries, low-stock alerts, and a movement history.
Containerized with Docker (Dockerfile + Docker Compose).

**Default login:** `admin` / `admin123` (change via `ADMIN_PASSWORD`). Admin can add/edit/delete
products and create staff accounts; staff can view stock and record sold/restock.

## Run with Docker Compose
    docker compose up --build        # open http://localhost:5000
    docker compose down              # stop (data is kept in the volume)

## Run with plain Docker
    docker build -t sari-sari-stock .
    docker run -d --name sari-sari-stock -p 5000:5000 \
      -e SECRET_KEY=mysecret -e ADMIN_PASSWORD=admin123 \
      -v store_data:/data sari-sari-stock

## Push to Docker Hub
    docker login
    docker tag sari-sari-stock YOUR_USERNAME/sari-sari-stock:latest
    docker push YOUR_USERNAME/sari-sari-stock:latest

## Useful commands (for the demo)
    docker images | docker ps | docker logs sari-sari-stock
    docker exec -it sari-sari-stock sh | docker stop/start/rm sari-sari-stock

## Credits
Built with Flask and Gunicorn. Written with AI assistance; the team reviewed and can explain the code.
