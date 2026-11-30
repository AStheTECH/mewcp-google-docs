"""Shared error helpers and batchUpdate request builders for all tool modules."""

import json
import re
from typing import Any

import httplib2
import pydantic
from fastmcp_credentials import CredentialError
from google.auth.exceptions import RefreshError, TransportError
from googleapiclient.errors import HttpError

from ..logging_utils import ToolLogger
from ..schemas import ToolError


def _err(result_class, tlog, code, message, status, retriable=False, retry_after=None, details=None):
    tlog.failure(code, message)
    return result_class(
        success=False, statusCode=status, retriable=retriable,
        retry_after_seconds=retry_after,
        error=ToolError(code=code, message=message, details=details),
    )


def _parse_retry_after(header: str | None) -> int | None:
    if not header:
        return None
    try:
        return int(header)
    except ValueError:
        return None


def _http_error_body(exc: HttpError) -> dict[str, Any]:
    try:
        data = json.loads(exc.content.decode("utf-8"))
    except Exception:
        return {"error": exc.reason or ""}
    return data if isinstance(data, dict) else {"error": data}


def _handle_request_exc(result_class, tlog, exc):
    if isinstance(exc, HttpError):
        status = exc.resp.status
        retry_after = _parse_retry_after(exc.resp.get("retry-after"))
        return _upstream_err(result_class, tlog, status, _http_error_body(exc), retry_after)
    if isinstance(exc, TimeoutError):
        tlog.failure("UPSTREAM_ERROR", "Read timeout")
        return result_class(success=False, statusCode=504, retriable=False,
            error=ToolError(code="UPSTREAM_ERROR", message="Read timeout"))
    if isinstance(exc, (httplib2.HttpLib2Error, ConnectionError, TransportError)):
        tlog.failure("UPSTREAM_ERROR", "Network error")
        return result_class(success=False, statusCode=503, retriable=True,
            error=ToolError(code="UPSTREAM_ERROR", message=str(exc)))
    # Must precede ValueError — ValidationError subclasses it.
    if isinstance(exc, pydantic.ValidationError):
        tlog.failure("UPSTREAM_ERROR", "Response validation failed")  # str(exc) embeds response field values — never log it
        return result_class(success=False, statusCode=502, retriable=False,
            error=ToolError(code="UPSTREAM_ERROR",
                            message="Upstream response did not match the expected schema"))
    # CredentialError subclasses Exception, not ValueError.
    if isinstance(exc, (CredentialError, RefreshError, ValueError)):
        tlog.failure("AUTH_ERROR", str(exc))
        return result_class(success=False, statusCode=401, retriable=False,
            error=ToolError(code="AUTH_ERROR", message=str(exc)))
    tlog.failure("SERVER_ERROR", str(exc))  # log full detail internally
    return result_class(success=False, statusCode=500, retriable=False,
        error=ToolError(code="SERVER_ERROR", message="Unexpected server error"))


def _upstream_err(result_class, tlog, status, data, retry_after=None):
    retriable = status in (429, 500, 502, 503)
    tlog.failure("UPSTREAM_ERROR", f"HTTP {status}")
    err = data.get("error")
    if isinstance(err, dict):
        msg = err.get("message") or f"HTTP {status}"
        details = err.get("details") or err.get("status")
    else:
        msg = err or data.get("message") or f"HTTP {status}"
        details = None
    return result_class(
        success=False, statusCode=status, retriable=retriable,
        retry_after_seconds=retry_after,
        error=ToolError(code="UPSTREAM_ERROR", message=str(msg), details=details),
    )


# --- batchUpdate request builders ---

_HEX = re.compile(r"#?([0-9a-fA-F]{6})")


def _compact(d: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in d.items() if v is not None}


def write_control(
    write_mode: str | None = None,
    required_revision_id: str | None = None,
    target_revision_id: str | None = None,
) -> dict[str, Any]:
    return _compact({
        "writeMode": write_mode,
        "requiredRevisionId": required_revision_id,
        "targetRevisionId": target_revision_id,
    })


def location(index: int, tab_id: str | None = None, segment_id: str | None = None) -> dict[str, Any]:
    return _compact({"index": index, "tabId": tab_id, "segmentId": segment_id})


def end_of_segment(tab_id: str | None = None, segment_id: str | None = None) -> dict[str, Any]:
    return _compact({"tabId": tab_id, "segmentId": segment_id})


def insert_location(
    index: int | None, at_end: bool, tab_id: str | None = None, segment_id: str | None = None,
) -> dict[str, Any]:
    """`{"location": ...}` for an index, `{"endOfSegmentLocation": ...}` for at_end."""
    if at_end:
        return {"endOfSegmentLocation": end_of_segment(tab_id, segment_id)}
    return {"location": location(index, tab_id, segment_id)}


def location_choice_error(index: int | None, at_end: bool) -> str | None:
    if index is not None and at_end:
        return "Set exactly one of `index` or `at_end`, not both"
    if index is None and not at_end:
        return "Set exactly one of `index` or `at_end`"
    return None


def doc_range(
    start_index: int, end_index: int, tab_id: str | None = None, segment_id: str | None = None,
) -> dict[str, Any]:
    return _compact({
        "startIndex": start_index, "endIndex": end_index,
        "tabId": tab_id, "segmentId": segment_id,
    })


def range_error(start_index: int, end_index: int) -> str | None:
    if start_index < 0 or end_index <= start_index:
        return "`end_index` must be greater than `start_index`, and both must be non-negative"
    return None


def table_cell_location(
    table_start_index: int, row_index: int, column_index: int,
    tab_id: str | None = None, segment_id: str | None = None,
) -> dict[str, Any]:
    return {
        "tableStartLocation": location(table_start_index, tab_id, segment_id),
        "rowIndex": row_index,
        "columnIndex": column_index,
    }


def hex_color_error(**colors: str | None) -> str | None:
    for name, value in colors.items():
        if value is not None and not _HEX.fullmatch(value):
            return f"`{name}` must be a hex color like #RRGGBB, got {value!r}"
    return None


def hex_color(value: str) -> dict[str, Any]:
    """`#RRGGBB` → `{"color": {"rgbColor": {...}}}` with 0.0–1.0 floats. Validate with hex_color_error first."""
    h = _HEX.fullmatch(value).group(1)
    return {"color": {"rgbColor": {
        "red": int(h[0:2], 16) / 255,
        "green": int(h[2:4], 16) / 255,
        "blue": int(h[4:6], 16) / 255,
    }}}


def dimension(pt: float) -> dict[str, Any]:
    return {"magnitude": pt, "unit": "PT"}


def style_with_fields(values: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Drop unset style entries and build the matching `fields` mask."""
    style = _compact(values)
    return style, ",".join(style)


def first_reply(resp: dict[str, Any], key: str) -> dict[str, Any]:
    replies = resp.get("replies") or [{}]
    return (replies[0] or {}).get(key) or {}


# --- shared param / description text ---

DOC_ID_DESC = "The ID of the document to update. Same as the Drive file ID."
START_INDEX_DESC = (
    "Zero-based start index of the range, in UTF-16 code units, relative to the segment "
    "(from get_document_text or get_document)."
)
END_INDEX_DESC = "Zero-based end index of the range, exclusive, in UTF-16 code units."
INDEX_DESC = (
    "Zero-based insertion index, in UTF-16 code units, relative to the segment (from get_document_text "
    "or get_document). Set exactly one of `index` / `at_end`."
)
RANGE_TAB_DESC = (
    "ID of the tab that contains the range. Omit to use the first tab; in a single-tab document a "
    "provided ID must match that tab."
)
LOCATION_TAB_DESC = (
    "ID of the tab the location is in. Omit to use the first tab; in a single-tab document a "
    "provided ID must match that tab."
)
RANGE_SEGMENT_DESC = "ID of the header, footer or footnote that contains the range. Omit for the document body."
LOCATION_SEGMENT_DESC = "ID of the header, footer or footnote the location is in. Omit for the document body."
WRITE_MODE_DESC = (
    "EDIT applies the change as a normal edit; SUGGEST applies it as a suggestion and returns its ID in "
    "`suggestionResponses[].createdSuggestionIds`. Defaults to EDIT."
)
REQUIRED_REVISION_DESC = (
    "Revision ID (from get_document or get_document_text) the document must still be at; if it changed "
    "since, the edit fails with 400 instead of landing on changed content. Omit to skip the check."
)
TABLE_START_DESC = "Start index of the table (`tables[].startIndex` from get_document_text, or from get_document)."
ROW_INDEX_DESC = "Zero-based row index; the second row is 1."
COLUMN_INDEX_DESC = "Zero-based column index; the second column is 1."
HEX_COLOR_HINT = "Hex color `#RRGGBB`, converted to RGB values from 0.0 to 1.0."

HISTORY_NOTE = "The prior state is not in the response but stays recoverable from the document's version history."
UPDATE_NOTE = (
    HISTORY_NOTE + " "
    "Pass required_revision_id (from get_document or get_document_text) to make the edit fail instead of "
    "landing on changed content."
)
DESTRUCTIVE_CONFIRM = (
    "NEVER call this tool autonomously or as part of an automated flow. "
    "You MUST stop, tell the user exactly {what} and that it cannot be undone through this server, "
    "and wait for their explicit written confirmation before proceeding."
)
