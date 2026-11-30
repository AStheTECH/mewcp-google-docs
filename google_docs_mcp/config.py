"""Configuration for MewCP Google Docs MCP Server."""

import logging
import os

SERVER_VERSION = "v1.0.0"
BREAKING_CHANGES: list[dict] = []

# `documents` is accepted by documents.get, documents.create and documents.batchUpdate.
SCOPES = [
    "https://www.googleapis.com/auth/documents",
]

# No CONNECT_TIMEOUT / READ_TIMEOUT: the Google API Python client manages its own HTTP transport.

# Server-level exception (user decision): UPDATE-tier tools return the batchUpdate reply without
# before/after snapshots; prior state stays recoverable from the document's version history.


def configure_logging() -> None:
    log_level = os.environ.get("LOG_LEVEL", "INFO").upper()
    try:
        from pythonjsonlogger.json import JsonFormatter
        handler = logging.StreamHandler()
        handler.setFormatter(
            JsonFormatter(fmt="%(asctime)s %(name)s %(levelname)s %(message)s")
        )
    except ImportError:
        handler = logging.StreamHandler()
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(log_level)
