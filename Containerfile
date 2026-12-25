FROM docker.io/library/python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3
WORKDIR /opt/prod/devlog
COPY deploy/container/requirements.txt .
RUN python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r requirements.txt && python -m pip check
COPY devlog/ ./devlog/
RUN test -s devlog/server/static/devlog.png && test -s devlog/server/static/landscape.png
COPY conf/devlog.json ./conf/devlog.json
# Keep root-owned sources readable even when built with an older publisher.
RUN chmod -R go+rX devlog conf
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    DB_HOST=db.lab.osoyalce.com DB_PORT=3306 DB_NAME=devlog DB_USER=devlog \
    DB_SSL_CA=/etc/ipa/ca.crt DB_PASSWORD_FILE=/run/secrets/devlog-database/value
USER 65532:65532
RUN python -c "from devlog.interface.Configuration import Configuration; Configuration()" && python -m devlog.server.main --version
EXPOSE 19700/tcp 19701/tcp
ENTRYPOINT ["python", "-m", "devlog.server.main"]
