FROM python:3.10-slim

WORKDIR /app

# Install system dependencies for database drivers
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    unixodbc \
    unixodbc-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Expose port 8000 (local/default; Render overrides via $PORT at runtime)
EXPOSE 8000

# Start FastAPI application — shell form so $PORT expands (Render/Railway set this dynamically)
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}
