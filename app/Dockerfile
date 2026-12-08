FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
ENV APP_HOST=0.0.0.0 \
    APP_PORT=8088
USER nobody
CMD ["python", "server.py"]
