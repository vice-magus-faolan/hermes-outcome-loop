# SPDX-License-Identifier: GPL-3.0-or-later
# Build dependencies online; execute the tests separately with networking disabled.
FROM python:3.14.0-slim-bookworm@sha256:9bbb8720ae0a24a6ca8dd678bfdf57818fe70caf54c52a53ec01d8db43405056
ARG HERMES_REF=v0.22.2
# The full commit HERMES_REF must resolve to; change both together.
ARG HERMES_COMMIT=d923a5eb487a17c0a68801bba9ef0f56c81040a8
LABEL org.hermes-outcome-loop.hermes-ref="$HERMES_REF" \
      org.hermes-outcome-loop.hermes-commit="$HERMES_COMMIT"
COPY docker/debian.sources /etc/apt/sources.list.d/debian.sources
RUN apt-get -o Acquire::Check-Valid-Until=false update && \
    apt-get install -y --no-install-recommends git ca-certificates && \
    rm -rf /var/lib/apt/lists/*
# Refuse a ref that doesn't resolve to HERMES_COMMIT before any Hermes code runs.
COPY docker/fetch-hermes.sh /opt/fetch-hermes.sh
RUN sh /opt/fetch-hermes.sh https://github.com/NousResearch/hermes-agent.git \
        "$HERMES_REF" "$HERMES_COMMIT" /opt/hermes && \
    git config --system --add safe.directory /opt/hermes
COPY requirements.txt requirements-test.txt /opt/
RUN PYTHONPATH=/opt/hermes python -m pm.build_env --source /opt/hermes --export-requirements /opt/core-requirements.txt && \
    PYTHONPATH=/opt/hermes python -m pm.build_env --source /opt/hermes --out /opt/runtime --no-install-project --python /usr/local/bin/python && \
    python -m pip --python /opt/runtime install --no-cache-dir -c /opt/core-requirements.txt -r /opt/requirements-test.txt && \
    chmod -R a+rX /opt/runtime
ENV HOME=/scratch/home TMPDIR=/scratch PYTHONDONTWRITEBYTECODE=1
ENV HERMES_TEST_SOURCE=/opt/hermes
USER 65532:65532
WORKDIR /source
ENTRYPOINT ["/opt/runtime/bin/python", "-B", "scripts/verify.py"]
