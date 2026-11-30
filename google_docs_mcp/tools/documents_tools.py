"""Documents group: get_document, get_document_text, create_document, batch_update_document."""

import logging
from typing import Any, Literal

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .. import service
from ..logging_utils import ToolLogger
from ..schemas.documents import (
    BatchUpdateDocumentData,
    BatchUpdateDocumentResult,
    CreateDocumentData,
    CreateDocumentResult,
    GetDocumentData,
    GetDocumentResult,
    GetDocumentTextData,
    GetDocumentTextResult,
)
from ._helpers import _err, _handle_request_exc, write_control

logger = logging.getLogger("google-docs-mcp.tools.documents")

SuggestionsViewMode = Literal[
    "DEFAULT_FOR_CURRENT_ACCESS", "SUGGESTIONS_INLINE",
    "PREVIEW_SUGGESTIONS_ACCEPTED", "PREVIEW_WITHOUT_SUGGESTIONS",
]
CommentsViewMode = Literal[
    "COMMENTS_VIEW_MODE_UNSPECIFIED", "COMMENTS_VIEW_MODE_DEFAULT_FOR_CURRENT_ACCESS",
    "COMMENTS_VIEW_MODE_OMITTED", "COMMENTS_VIEW_MODE_INCLUDED",
]

_OBJECT_REPLACEMENT = "￼"


def _flatten_tabs(tabs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for tab in tabs:
        out.append(tab)
        out.extend(_flatten_tabs(tab.get("childTabs") or []))
    return out


def _paragraph_text(paragraph: dict[str, Any]) -> str:
    parts = []
    for el in paragraph.get("elements") or []:
        run = el.get("textRun")
        if run is not None:
            parts.append(run.get("content", ""))
        else:
            width = el.get("endIndex", 0) - el.get("startIndex", 0)
            parts.append(_OBJECT_REPLACEMENT * max(width, 0))
    return "".join(parts)


def _walk_content(
    content: list[dict[str, Any]],
    paragraphs: list[dict[str, Any]],
    tables: list[dict[str, Any]],
    cell: tuple[int, int, int] | None = None,
) -> None:
    for el in content:
        if "paragraph" in el:
            para = el["paragraph"]
            entry: dict[str, Any] = {
                "startIndex": el.get("startIndex", 0),
                "endIndex": el.get("endIndex", 0),
                "text": _paragraph_text(para),
                "style": (para.get("paragraphStyle") or {}).get("namedStyleType"),
            }
            list_id = (para.get("bullet") or {}).get("listId")
            if list_id:
                entry["listId"] = list_id
            if cell is not None:
                entry["tableStartIndex"], entry["rowIndex"], entry["columnIndex"] = cell
            paragraphs.append(entry)
        elif "table" in el:
            table = el["table"]
            start = el.get("startIndex", 0)
            entry = {
                "startIndex": start,
                "rows": table.get("rows", 0),
                "columns": table.get("columns", 0),
                "mergedCells": [],
            }
            tables.append(entry)
            for r, row in enumerate(table.get("tableRows") or []):
                for c, table_cell in enumerate(row.get("tableCells") or []):
                    cell_style = table_cell.get("tableCellStyle") or {}
                    row_span = cell_style.get("rowSpan", 1)
                    column_span = cell_style.get("columnSpan", 1)
                    if row_span > 1 or column_span > 1:
                        entry["mergedCells"].append({
                            "rowIndex": r, "columnIndex": c, "rowSpan": row_span, "columnSpan": column_span,
                        })
                    _walk_content(table_cell.get("content") or [], paragraphs, tables, (start, r, c))


def _segment_text(segment: dict[str, Any]) -> str:
    paragraphs: list[dict[str, Any]] = []
    _walk_content(segment.get("content") or [], paragraphs, [])
    return "".join(p["text"] for p in paragraphs)


def _render_tab(tab: dict[str, Any]) -> dict[str, Any]:
    props = tab.get("tabProperties") or {}
    doc_tab = tab.get("documentTab") or {}
    paragraphs: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    _walk_content((doc_tab.get("body") or {}).get("content") or [], paragraphs, tables)
    return {
        "tabId": props.get("tabId"),
        "title": props.get("title"),
        "parentTabId": props.get("parentTabId", ""),
        "paragraphs": paragraphs,
        "tables": tables,
        "headers": [
            {"headerId": h.get("headerId", hid), "text": _segment_text(h)}
            for hid, h in (doc_tab.get("headers") or {}).items()
        ],
        "footers": [
            {"footerId": f.get("footerId", fid), "text": _segment_text(f)}
            for fid, f in (doc_tab.get("footers") or {}).items()
        ],
    }


def register_documents_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="get_document",
        description=(
            "Gets the latest version of a Google Docs document and returns the full structural JSON: "
            "documentId, title, revisionId, and every tab (child tabs nested under `childTabs`) with its body "
            "content, element start/end indexes, styles, headers, footers, inline objects and lists. "
            "Comment and suggestion threads are included only with comments_view_mode COMMENTS_VIEW_MODE_INCLUDED, "
            "which needs suggestions_view_mode SUGGESTIONS_INLINE. The output is large; use get_document_text to "
            "locate edit positions. The document ID is the Drive file ID; the Docs API has no list or search, so "
            "find IDs with Drive tools."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True),
    )
    def get_document(
        document_id: str = Field(description="The ID of the document to retrieve. Same as the Drive file ID."),
        include_tabs_content: bool = Field(
            default=True,
            description="When true, content for every tab populates `tabs`. When false, only the first tab's "
            "content is returned in the legacy top-level `body` / `headers` / `footers` fields and `tabs` is "
            "empty. Defaults to true (the provider default is false).",
        ),
        suggestions_view_mode: SuggestionsViewMode = Field(
            default="DEFAULT_FOR_CURRENT_ACCESS",
            description="How suggestions are shown: inline, previewed as accepted, or previewed as rejected. "
            "Indexes differ between modes, so read in the mode the edits will target; edits must be based on "
            "SUGGESTIONS_INLINE. Defaults to DEFAULT_FOR_CURRENT_ACCESS.",
        ),
        comments_view_mode: CommentsViewMode = Field(
            default="COMMENTS_VIEW_MODE_OMITTED",
            description="Whether comment and suggestion threads are returned. Any value other than the default "
            "needs include_tabs_content=true. COMMENTS_VIEW_MODE_INCLUDED needs suggestions_view_mode "
            "SUGGESTIONS_INLINE. COMMENTS_VIEW_MODE_DEFAULT_FOR_CURRENT_ACCESS needs suggestions_view_mode "
            "SUGGESTIONS_INLINE or DEFAULT_FOR_CURRENT_ACCESS. Defaults to COMMENTS_VIEW_MODE_OMITTED.",
        ),
    ) -> GetDocumentResult:
        tlog = ToolLogger(logger, "get_document")

        if comments_view_mode != "COMMENTS_VIEW_MODE_OMITTED" and not include_tabs_content:
            return _err(GetDocumentResult, tlog, "VALIDATION_ERROR",
                        "comments_view_mode requires include_tabs_content=true", 400)
        if (comments_view_mode == "COMMENTS_VIEW_MODE_INCLUDED"
                and suggestions_view_mode != "SUGGESTIONS_INLINE"):
            return _err(GetDocumentResult, tlog, "VALIDATION_ERROR",
                        "comments_view_mode COMMENTS_VIEW_MODE_INCLUDED requires "
                        "suggestions_view_mode SUGGESTIONS_INLINE", 400)
        if (comments_view_mode == "COMMENTS_VIEW_MODE_DEFAULT_FOR_CURRENT_ACCESS"
                and suggestions_view_mode not in ("SUGGESTIONS_INLINE", "DEFAULT_FOR_CURRENT_ACCESS")):
            return _err(GetDocumentResult, tlog, "VALIDATION_ERROR",
                        "comments_view_mode COMMENTS_VIEW_MODE_DEFAULT_FOR_CURRENT_ACCESS requires "
                        "suggestions_view_mode SUGGESTIONS_INLINE or DEFAULT_FOR_CURRENT_ACCESS", 400)

        params: dict[str, Any] = {
            "documentId": document_id,
            "includeTabsContent": include_tabs_content,
            "suggestionsViewMode": suggestions_view_mode,
        }
        if comments_view_mode != "COMMENTS_VIEW_MODE_OMITTED":
            params["commentsViewMode"] = comments_view_mode

        try:
            resp = service.get_service().documents().get(**params).execute()
            data = GetDocumentData(**resp)
            tlog.success()
            return GetDocumentResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(GetDocumentResult, tlog, exc)

    @mcp.tool(
        name="get_document_text",
        description=(
            "Returns a compact text rendering of a Google Docs document for locating edit positions, instead of the "
            "full structural JSON: per tab (child tabs listed right after their parent), every paragraph's text with "
            "its UTF-16 startIndex/endIndex, named style, list ID and, inside tables, the table start index and "
            "row/column; plus each table's start index, size and merged cells, and header/footer text with their "
            "IDs. Non-text elements (images, page breaks, smart chips) appear as U+FFFC characters so startIndex "
            "plus the offset in `text` is the document index. Also returns revisionId to pass as "
            "required_revision_id on edits. Indexes differ between suggestion view modes, so read in the mode the "
            "edits will target. The document ID is the Drive file ID; the Docs API has no list or search, so find "
            "IDs with Drive tools."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True),
    )
    def get_document_text(
        document_id: str = Field(description="The ID of the document to retrieve. Same as the Drive file ID."),
        tab_id: str | None = Field(
            default=None,
            description="Return only this tab and its child tabs. Omit to return all tabs. An unknown ID "
            "returns an error listing the available tab IDs.",
        ),
        suggestions_view_mode: SuggestionsViewMode = Field(
            default="DEFAULT_FOR_CURRENT_ACCESS",
            description="How suggestions are shown: inline, previewed as accepted, or previewed as rejected. "
            "Indexes differ between modes, so read in the mode the edits will target. Defaults to "
            "DEFAULT_FOR_CURRENT_ACCESS.",
        ),
    ) -> GetDocumentTextResult:
        tlog = ToolLogger(logger, "get_document_text")

        try:
            resp = service.get_service().documents().get(
                documentId=document_id,
                includeTabsContent=True,
                suggestionsViewMode=suggestions_view_mode,
            ).execute()
        except Exception as exc:
            return _handle_request_exc(GetDocumentTextResult, tlog, exc)

        all_tabs = _flatten_tabs(resp.get("tabs") or [])
        if tab_id is None:
            selected = all_tabs
        else:
            match = next(
                (t for t in all_tabs if (t.get("tabProperties") or {}).get("tabId") == tab_id), None,
            )
            if match is None:
                available = [(t.get("tabProperties") or {}).get("tabId") for t in all_tabs]
                return _err(GetDocumentTextResult, tlog, "VALIDATION_ERROR",
                            f"No tab with id {tab_id!r}. Available tab IDs: {', '.join(map(str, available))}",
                            404, details={"available_tab_ids": available})
            selected = _flatten_tabs([match])

        try:
            data = GetDocumentTextData(
                documentId=resp.get("documentId", document_id),
                title=resp.get("title"),
                revisionId=resp.get("revisionId"),
                tabs=[_render_tab(t) for t in selected],
            )
        except Exception as exc:
            return _handle_request_exc(GetDocumentTextResult, tlog, exc)
        tlog.success()
        return GetDocumentTextResult(success=True, statusCode=200, data=data)

    @mcp.tool(
        name="create_document",
        description=(
            "Creates a blank Google Docs document with the given title and returns only its documentId, title, "
            "revisionId and tabs (tabId, title, index); the new body is one empty paragraph, so insert at "
            "index 1 or use at_end. Only the title is set; add content afterwards with the edit tools using the "
            "returned documentId."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def create_document(
        title: str = Field(description="The title of the document."),
    ) -> CreateDocumentResult:
        tlog = ToolLogger(logger, "create_document")
        try:
            resp = service.get_service().documents().create(body={"title": title}).execute()
            data = CreateDocumentData(
                documentId=resp.get("documentId"),
                title=resp.get("title"),
                revisionId=resp.get("revisionId"),
                tabs=[
                    {k: (t.get("tabProperties") or {}).get(k) for k in ("tabId", "title", "index")}
                    for t in resp.get("tabs") or []
                ],
            )
            tlog.success()
            return CreateDocumentResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(CreateDocumentResult, tlog, exc)

    @mcp.tool(
        name="batch_update_document",
        description=(
            "DESTRUCTIVE — REQUIRES EXPLICIT USER CONFIRMATION BEFORE CALLING. "
            "Applies a list of raw Docs API batchUpdate requests to a document in one atomic call; the requests can "
            "delete or overwrite any content, tabs, headers, footers, comments or styles. Every request is validated "
            "first: if any is invalid the whole batch fails and nothing is applied. Removed or overwritten content is "
            "not returned and cannot be restored through this server, only by hand from the document's version "
            "history. Returns documentId, replies (one per request, in order), writeControl, suggestionResponses and "
            "commentUpdateState. Use the single-request tools for one edit; use this for several edits that must "
            "land together or for request types without their own tool (named ranges, section breaks, footnotes, "
            "smart chips, dropdowns, positioned objects). Order requests by descending index so earlier edits do not "
            "shift later indexes. With write_mode SUGGEST the batch fails if it contains addDocumentTab, "
            "createNamedRange, deleteFooter, deleteHeader, deleteNamedRange, deleteTab, updateDocumentTabProperties "
            "or updateTableColumnProperties. Writes are limited to 60 per minute per user (429 when exceeded). "
            "NEVER call this tool autonomously or as part of an automated flow. "
            "You MUST stop, tell the user exactly what the requests will change or delete and that it cannot be "
            "undone through this server, and wait for their explicit written confirmation before proceeding."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True),
    )
    def batch_update_document(
        document_id: str = Field(description="The ID of the document to update. Same as the Drive file ID."),
        requests: list[dict[str, Any]] = Field(
            description="Updates to apply, in order. Each item is one Request object with exactly one "
            "request-type key, e.g. {\"insertText\": {\"location\": {\"index\": 1}, \"text\": \"Hi\"}}. Schema per "
            "type: https://developers.google.com/workspace/docs/api/reference/rest/v1/documents/request",
        ),
        write_mode: Literal["EDIT", "SUGGEST"] = Field(
            default="EDIT",
            description="EDIT applies the updates as normal edits; SUGGEST applies them as suggestions. "
            "Defaults to EDIT.",
        ),
        required_revision_id: str | None = Field(
            default=None,
            description="Revision ID (from get_document or get_document_text) the document must still be at; "
            "if it changed since, the batch fails with 400 instead of applying. Omit to skip the check. "
            "Set at most one of required_revision_id / target_revision_id.",
        ),
        target_revision_id: str | None = Field(
            default=None,
            description="Revision ID the requests were written against; collaborator changes made since are "
            "merged with these requests by the Docs server. Valid only for recent revisions (usually a few "
            "minutes); too old a revision fails with 400. Omit for no merging. Set at most one of "
            "required_revision_id / target_revision_id.",
        ),
    ) -> BatchUpdateDocumentResult:
        tlog = ToolLogger(logger, "batch_update_document")

        if not requests:
            return _err(BatchUpdateDocumentResult, tlog, "VALIDATION_ERROR",
                        "`requests` must contain at least one request", 400)
        bad = [i for i, r in enumerate(requests) if not isinstance(r, dict) or len(r) != 1]
        if bad:
            return _err(BatchUpdateDocumentResult, tlog, "VALIDATION_ERROR",
                        f"Each request needs exactly one request-type key; invalid at positions {bad}", 400)
        if required_revision_id and target_revision_id:
            return _err(BatchUpdateDocumentResult, tlog, "VALIDATION_ERROR",
                        "Set at most one of `required_revision_id` / `target_revision_id`", 400)

        try:
            resp = service.batch_update(
                document_id, requests,
                write_control(write_mode, required_revision_id, target_revision_id),
            )
            data = BatchUpdateDocumentData(**resp)
            tlog.success()
            return BatchUpdateDocumentResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(BatchUpdateDocumentResult, tlog, exc)
