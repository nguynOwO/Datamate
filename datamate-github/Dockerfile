# CPU baseline. Override BASE_IMAGE with the organizers' required image before submission.
# GPU/model integration requires their CUDA >=12.8 image and matching libraries.
ARG BASE_IMAGE=python:3.12-slim
FROM ${BASE_IMAGE}
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY baseline.py analytics.py evaluate.py predict.sh README.md ./
RUN chmod +x /app/predict.sh
ENV PYTHONUNBUFFERED=1
ENTRYPOINT ["/app/predict.sh"]

