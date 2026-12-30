FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml ./
COPY bot ./bot
RUN pip install --no-cache-dir .
RUN useradd --create-home bot && mkdir /data && chown bot /data
USER bot
ENV DATA_DIR=/data
VOLUME /data
CMD ["python", "-m", "bot"]
