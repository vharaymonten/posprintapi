REMOTE_PATH := /home/administrator/deployment/posprintapi

SSH_USER    ?= administrator
SSH_HOST    ?= 103.230.48.109
SSH_PORT    ?= 2222

TARGET      := $(SSH_USER)@$(SSH_HOST)
SSH         := ssh -p $(SSH_PORT)

# Source that goes into the image. printers.yaml, printers.sqlite3 and the
# data volume stay owned by the server and are never overwritten.
SYNC_DIRS   := app receipt_templates logo
SYNC_FILES  := Dockerfile docker-compose.yml requirements.txt .dockerignore API_CONTRACTS.md
RSYNC       := rsync -az --delete --exclude '__pycache__' --exclude '*.pyc' --exclude '.DS_Store' -e "$(SSH)"

PYTHON      ?= python3

.PHONY: test deploy rollback status logs

test:
	$(PYTHON) -m pytest -q

# Run the tests, copy the source, rebuild the image and restart the container.
# The running image is tagged :previous first so `make rollback` can restore it.
# No sudo needed: the SSH user owns the folder and is in the docker group.
deploy: test
	@echo "🚀  Deploying to $(TARGET):$(REMOTE_PATH) (port $(SSH_PORT)) ..."
	$(RSYNC) $(SYNC_DIRS) $(TARGET):$(REMOTE_PATH)/
	rsync -az -e "$(SSH)" $(SYNC_FILES) $(TARGET):$(REMOTE_PATH)/
	$(SSH) $(TARGET) 'set -e; cd $(REMOTE_PATH); \
	  docker tag posprintapi-printer-api:latest posprintapi-printer-api:previous 2>/dev/null || true; \
	  docker compose up -d --build; \
	  for i in $$(seq 1 20); do \
	    if curl -fsS http://localhost:9191/health >/dev/null 2>&1; then echo "✅  printer-api is healthy"; exit 0; fi; \
	    sleep 1; \
	  done; \
	  echo "❌  printer-api did not become healthy; run make logs, or make rollback"; exit 1'

# Put the previous image back (the one deployed before the last `make deploy`).
rollback:
	$(SSH) $(TARGET) 'set -e; cd $(REMOTE_PATH); \
	  docker image inspect posprintapi-printer-api:previous >/dev/null; \
	  docker tag posprintapi-printer-api:previous posprintapi-printer-api:latest; \
	  docker compose up -d --no-build; \
	  sleep 3; curl -fsS http://localhost:9191/health && echo; echo "↩️   Rolled back"'

status:
	$(SSH) $(TARGET) 'docker ps --filter name=printer-api --format "{{.Names}}  {{.Status}}  {{.Ports}}"; curl -fsS http://localhost:9191/api/v1/print-queue; echo'

logs:
	$(SSH) $(TARGET) 'docker logs --tail 100 printer-api'
