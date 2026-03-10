#!/usr/bin/env bash
set -euo pipefail

# Bootstrap script for preparing a remote host.
# Usage: ssh <host> 'bash -s' < scripts/setup_remote.sh

echo "--- Installing system packages ---"
sudo apt-get update -qq
sudo apt-get install -y -qq git tmux htop curl

echo "--- Installing uv ---"
curl -LsSf https://astral.sh/uv/install.sh | sh

echo "--- Verifying GPU access ---"
if command -v nvidia-smi &>/dev/null; then
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
else
    echo "nvidia-smi not found; no GPU detected."
fi

echo "--- Verifying Docker ---"
if command -v docker &>/dev/null; then
    docker --version
else
    echo "Docker not installed."
fi

echo "--- Remote bootstrap complete ---"
