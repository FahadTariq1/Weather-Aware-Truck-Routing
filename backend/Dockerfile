FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt "waitress>=3.0.2,<4" \
    && useradd --uid 10001 --create-home routecast \
    && mkdir /data && chown routecast:routecast /data
COPY manage.py docker_start.py ./
COPY config/ ./config/
USER routecast
EXPOSE 8000
CMD ["python", "docker_start.py"]
