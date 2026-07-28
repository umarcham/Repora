# Use official Python runtime as a parent image
FROM python:3.10-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8080

# Install system dependencies
# We need LibreOffice and Java for PDF conversion
RUN apt-get update && apt-get install -y \
    libreoffice \
    libreoffice-java-common \
    default-jre \
    fonts-liberation \
    procps \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Install python dependencies
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy project including static, templates, and code
COPY . /app/

# Expose port (Cloud Run sets PORT env var, defaulting to 8080 if not set)
EXPOSE 8080

# Run gunicorn
# 1 worker usually enough for demo, maybe 2. 
# Timeout increased because PDF generation / LLM calls can be slow.
# 2 workers × 4 threads = handles 8 concurrent requests
# gthread = I/O-friendly worker class (non-blocking for LLM/GCS calls)
# --log-level info = structured logs visible in Cloud Logging
CMD exec gunicorn --bind :$PORT --workers 2 --threads 4 --worker-class gthread --timeout 120 --log-level info app:app
