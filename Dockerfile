FROM node:22-bookworm-slim

# Pinned on purpose: the version only changes when you change it here and rebuild.
ARG CLAUDE_CODE_VERSION=2.1.358
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates python3 tini \
    && rm -rf /var/lib/apt/lists/* \
    && npm install -g --no-fund --no-audit "@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}" \
    && npm cache clean --force \
    && claude --version

RUN useradd --uid 10001 --create-home bridge
COPY bridge.py /app/bridge.py
USER bridge
ENV HOST=0.0.0.0 BRIDGE_KEY_FILE=/run/bridge.key DISABLE_AUTOUPDATER=1 PYTHONUNBUFFERED=1
EXPOSE 7731
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python3", "/app/bridge.py"]
