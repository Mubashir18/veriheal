# VeriHeal runner image (CPU). The target LLM runs in a separate Ollama container (docker-compose.yml).
FROM python:3.11-slim

ENV PIP_NO_CACHE_DIR=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
# CPU torch wheels keep the image small; the classifiers are small (22M-110M parameters).
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch \
    && pip install -e ".[models,notebooks,dev]"
COPY . .

# Default: the CPU smoke test (mock LLM, real garak). Override the command for real runs.
CMD ["veriheal", "session", "--mock", "--profile", "smoke", "--runs-root", "/app/runs", "--session", "docker-smoke"]
