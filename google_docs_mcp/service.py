"""Upstream API client for MewCP Google Docs MCP Server."""

import logging
from typing import Any

from fastmcp_credentials import get_credentials
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

logger = logging.getLogger("google-docs-mcp.service")


def get_service():
    cred = get_credentials()
    if not cred.access_token:
        raise ValueError("No OAuth access token available in credentials")
    return build(
        "docs", "v1",
        credentials=Credentials(token=cred.access_token),
        cache_discovery=False,
    )


def batch_update(
    document_id: str,
    requests: list[dict[str, Any]],
    write_control: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"requests": requests}
    control = {k: v for k, v in (write_control or {}).items() if v is not None}
    if control:
        body["writeControl"] = control
    resp = get_service().documents().batchUpdate(
        documentId=document_id, body=body,
    ).execute()
    # Google returns [{}] per request when no suggestion changed; drop it so EDIT replies stay uniform.
    if not any(resp.get("suggestionResponses") or []):
        resp.pop("suggestionResponses", None)
    return resp
