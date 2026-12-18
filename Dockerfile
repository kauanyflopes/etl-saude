FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY sql ./sql
COPY tests ./tests
ENV PYTHONUNBUFFERED=1 RAW_DIR=/app/data/raw
CMD ["python", "src/pipeline.py"]
