FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace/click
RUN git clone --no-checkout https://github.com/pallets/click . \
    && git checkout --detach 1d038f270701498433cb432f54db89f95f07a845 \
    && test "$(git rev-parse HEAD)" = "1d038f270701498433cb432f54db89f95f07a845" \
    && python -m pip install --no-cache-dir -e . pytest==8.4.1

