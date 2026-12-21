FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-server.lock .
RUN pip install --no-cache-dir -r requirements-server.lock && pip check
COPY alembic.ini .
COPY alembic/ alembic/
COPY server/ server/
USER 10001:10001
CMD ["sh", "-ec", "python -m alembic upgrade head && exec python -m uvicorn server.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
