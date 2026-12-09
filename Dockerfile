# ---------- Stage 1: builder ----------
# Installs the dependencies and downloads the model. Nothing from this stage
# reaches the final image except the two folders copied below.
FROM python:3.11-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/opt/hf

# A virtual env in one folder, so the runtime stage can copy it whole.
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Dependencies first: this layer stays cached until requirements.txt changes.
COPY requirements.txt .
# CPU-only torch. On amd64 the default wheel brings gigabytes of CUDA (GPU)
# libraries that this service never uses.
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu \
    -r requirements.txt

# Download the pinned model now, using the same settings and loader as the app,
# so the running container never needs to reach Hugging Face.
COPY app/__init__.py app/__init__.py
COPY app/core app/core
COPY app/models app/models
RUN python -c "from app.models.loader import model_loader; model_loader.load_classifier()"


# ---------- Stage 2: runtime ----------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    HF_HOME=/opt/hf \
    HF_HUB_OFFLINE=1

# An unprivileged user: a bug in the app cannot change the code or the system.
RUN useradd --create-home --uid 10001 appuser

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
# The model cache must be writable: transformers creates lock files in it.
COPY --from=builder --chown=appuser /opt/hf /opt/hf
# Allowlist: only the application code. Tests, scripts, evaluation data and
# local files never enter the image. The code stays owned by root (read-only).
COPY app ./app

USER appuser

EXPOSE 8000
# Cloud Run tells the app which port to use in $PORT; locally it is 8000.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
