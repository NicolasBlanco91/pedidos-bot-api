FROM python:3.12-slim

# Print logs immediately instead of buffering them.
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Copy requirements first so Docker caches the pip install layer when only code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Run as a non-root user: if the app is compromised, the attacker is not root in the container.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
