# Air-gapped runtime container for Kavach-PQ (TRL-3 Proof-of-Concept)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    STREAMLIT_SERVER_HEADLESS=true

WORKDIR /app

# Create non-root operator user
RUN useradd --create-home --shell /bin/bash kavach

COPY pyproject.toml requirements.txt ./
COPY src ./src
COPY app.py ./
COPY docs ./docs

RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir --no-deps -e . && \
    chown -R kavach:kavach /app

USER kavach

EXPOSE 8501

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
