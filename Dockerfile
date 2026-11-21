# Container for the hosted demo (Hugging Face Spaces, Docker SDK).
FROM python:3.11-slim

# Spaces run the container as user 1000; give it a home and a writable app dir.
RUN useradd -m -u 1000 user
ENV HOME=/home/user \
    HF_HOME=/home/user/.cache/huggingface \
    PYTHONUNBUFFERED=1
WORKDIR /app

# CPU-only PyTorch keeps the image far smaller than the default CUDA build.
COPY requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

COPY --chown=user . .
USER user

# Download the embedding model and embed every passage at build time,
# so the first visitor doesn't wait for either.
RUN python -c "from labcompass import LabCompass; LabCompass().semantic"

EXPOSE 7860
CMD ["python", "app.py", "--host", "0.0.0.0", "--port", "7860"]
