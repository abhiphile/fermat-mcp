FROM python:3.14-slim

# Install curl and uv (https://github.com/astral-sh/uv) using official install script
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && curl -LsSf https://astral.sh/uv/install.sh | sh

# Set work directory
WORKDIR /app

# Copy project files
COPY . .

# Make setup.sh executable
RUN chmod +x setup.sh

# Ensure uv is in PATH for all processes
ENV PATH="/root/.local/bin:${PATH}"

# Use setup.sh as entrypoint (it will handle venv, deps, and server)
CMD ["./setup.sh"]
