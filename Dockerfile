# VectorHive Headless FreeCAD RLVR Environment (Linux)
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    freecad-python3 \
    python3 \
    python3-pip \
    xvfb \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONPATH="/usr/lib/freecad-python3/lib:/usr/share/freecad/Mod:${PYTHONPATH}"
ENV FREECAD_PYTHON="/usr/bin/python3"

WORKDIR /env
COPY . /env

# Default: verify all 5 golden reference solutions pass 100%
CMD ["python3", "run_eval.py", "--all", "--mode", "golden"]
