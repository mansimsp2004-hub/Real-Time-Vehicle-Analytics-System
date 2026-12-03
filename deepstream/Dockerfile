FROM ghcr.io/nvidia/deepstream:9.2-samples-multiarch

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpython3.12 \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install --no-cache-dir --break-system-packages \
    /opt/nvidia/deepstream/deepstream/service-maker/python/pyservicemaker-*.whl \
    pyyaml \
    psycopg2-binary \
    python-dotenv \
    onnx \
    numpy

WORKDIR /app
COPY . /app

RUN python3 make_color_model.py

CMD ["python3", "pipeline.py"]
