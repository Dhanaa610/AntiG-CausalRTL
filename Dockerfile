FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1 \
    RUSTUP_HOME=/usr/local/rustup \
    CARGO_HOME=/usr/local/cargo \
    PATH="/usr/local/cargo/bin:/root/.local/bin:${PATH}"

# Pinned tool versions
ARG RUST_VERSION=1.82.0
ARG SBY_TAG=yosys-0.45
ARG PYSLANG_VERSION=6.0.0
ARG COCOTB_VERSION=1.9.2

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    curl \
    git \
    iverilog \
    verilator \
    yosys \
    z3 \
    python3 \
    python3-pip \
    python3-venv \
    nodejs \
    npm \
    && rm -rf /var/lib/apt/lists/*

# Install SymbiYosys (sby) pinned to tag
RUN git clone --depth 1 --branch "${SBY_TAG}" https://github.com/YosysHQ/sby.git /tmp/sby \
    && make -C /tmp/sby install \
    && rm -rf /tmp/sby

# Install Rust (pinned)
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain "${RUST_VERSION}" \
    && rustup component add clippy rustfmt

# Install uv
RUN curl -LsSf https://astral.sh/uv/install.sh | sh

WORKDIR /workspace
COPY pyproject.toml README.md SUPPORTED.md CLAUDE.md ./
COPY python ./python
COPY crates ./crates
COPY Cargo.toml ./

RUN uv pip install --break-system-packages -e ".[dev,api]" \
    "pyslang==${PYSLANG_VERSION}" \
    "cocotb==${COCOTB_VERSION}"

CMD ["causalrtl", "doctor"]
