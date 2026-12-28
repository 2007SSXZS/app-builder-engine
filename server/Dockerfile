FROM python:3.12-slim

WORKDIR /app
COPY engine_server.py /app/engine_server.py
EXPOSE 8080
VOLUME ["/data"]

CMD ["python", "engine_server.py", "--host", "0.0.0.0", "--port", "8080", "--database", "/data/engine.db"]
