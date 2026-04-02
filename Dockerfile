FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY data ./data

ENV PYTHONPATH=/app/src
ENV CLIMATE_HOST=0.0.0.0
ENV PORT=8000

EXPOSE 8000

CMD ["python", "-m", "climate_agents.dashboard", "--refresh-live"]

