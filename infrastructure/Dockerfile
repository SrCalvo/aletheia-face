FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY server/requirements.txt /app/server/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/server/requirements.txt

COPY server/ /app/server/
COPY sdk/javascript/ /app/sdk/javascript/
COPY examples/vanilla-web/ /app/examples/vanilla-web/

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--app-dir", "/app/server", "--host", "0.0.0.0", "--port", "8000"]
