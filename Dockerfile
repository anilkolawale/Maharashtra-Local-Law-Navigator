# Use a lightweight official Python runtime as a base image
FROM python:3.10-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV HOST=0.0.0.0
ENV PORT=8000

# Set working directory
WORKDIR /app

# Install system dependencies (required for compiling/linking C++ extensions)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file first for layer caching
COPY RAG/requirements.txt /app/RAG/requirements.txt

# Install python dependencies
RUN pip install --no-cache-dir -r RAG/requirements.txt

# Copy backend files
COPY RAG/backend /app/RAG/backend

# Copy frontend files
COPY RAG/frontend /app/RAG/frontend

# Copy data and indexes directories
COPY RAG/data /app/RAG/data
COPY RAG/indexes /app/RAG/indexes

# Expose port
EXPOSE 8000

# Run FastAPI backend main.py launcher
CMD ["python", "RAG/backend/main.py"]
