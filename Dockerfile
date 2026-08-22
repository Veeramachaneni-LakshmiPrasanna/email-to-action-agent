# AutoEmail AI - Enterprise Dockerfile
FROM python:3.10-slim

WORKDIR /app

# Copy application files
COPY . /app

# Expose server port
EXPOSE 8080

# Environment variables
ENV PYTHONUNBUFFERED=1

# Command to launch Web Dashboard Server
CMD ["python", "server.py"]
