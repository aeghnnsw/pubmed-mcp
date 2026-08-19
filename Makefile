.PHONY: install configure print-mcp

ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
VENV := $(ROOT)/venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
SERVER := $(ROOT)/server.py
CONFIG_DIR := $(HOME)/.pubmed-mcp
CONFIG_FILE := $(CONFIG_DIR)/.env

install:
	python3 -m venv "$(VENV)"
	"$(PIP)" install --upgrade pip
	"$(PIP)" install -r "$(ROOT)/requirements.txt"

configure:
	@mkdir -p "$(CONFIG_DIR)"
	@if [ -f "$(CONFIG_FILE)" ] && [ "$(FORCE)" != "1" ]; then \
		echo "Already exists: $(CONFIG_FILE)"; \
		echo "Re-run with: make configure FORCE=1"; \
		exit 1; \
	fi
	@printf "NCBI API key (optional, Enter to skip): "; \
	read NCBI_API_KEY; \
	printf "NCBI email (optional, Enter to skip): "; \
	read NCBI_EMAIL; \
	umask 077; \
	printf '%s\n' \
		'# PubMed MCP Server Configuration' \
		'# Get an API key at: https://www.ncbi.nlm.nih.gov/account/settings/' \
		"NCBI_API_KEY=$$NCBI_API_KEY" \
		"NCBI_EMAIL=$$NCBI_EMAIL" \
		> "$(CONFIG_FILE)"
	@chmod 600 "$(CONFIG_FILE)"
	@echo "Wrote $(CONFIG_FILE)"

print-mcp:
	@if [ ! -x "$(PYTHON)" ]; then \
		echo "venv not found. Run: make install" >&2; \
		exit 1; \
	fi
	@printf '%s\n' \
		'{' \
		'  "mcpServers": {' \
		'    "pubmed": {' \
		'      "command": "$(PYTHON)",' \
		'      "args": ["$(SERVER)"]' \
		'    }' \
		'  }' \
		'}'
	@echo
	@echo "Credentials: $(CONFIG_FILE)  (run: make configure)"
