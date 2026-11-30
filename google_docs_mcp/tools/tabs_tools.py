"""Tabs group: add_document_tab, delete_tab, update_document_tab_properties."""

import logging

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .. import service
from ..logging_utils import ToolLogger
from ..schemas.tabs import (
    AddDocumentTabData,
    AddDocumentTabResult,
    DeleteTabData,
    DeleteTabResult,
    UpdateDocumentTabPropertiesData,
    UpdateDocumentTabPropertiesResult,
)
from ._helpers import (
    DESTRUCTIVE_CONFIRM,
    DOC_ID_DESC,
    HISTORY_NOTE,
    _err,
    _handle_request_exc,
    first_reply,
    style_with_fields,
)

logger = logging.getLogger("google-docs-mcp.tools.tabs")

_EMOJI_DESC = (
    "Emoji icon shown with the tab: exactly one emoji, otherwise the call fails with 400."
)


def register_tabs_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="add_document_tab",
        description=(
            "Adds a new empty tab to a document, at the given position among its siblings (later tabs shift up by "
            "one) and optionally nested under a parent tab, and returns the new tab's properties (tabId, title, "
            "index, parentTabId, nestingLevel). All properties are optional. Tab changes are applied as normal "
            "edits; they cannot be made as suggestions."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def add_document_tab(
        document_id: str = Field(description=DOC_ID_DESC),
        title: str | None = Field(default=None, description="User-visible name of the tab. Omit for the default name."),
        index: int | None = Field(
            default=None, description="Zero-based position of the tab within its parent. Omit for the default position.",
        ),
        parent_tab_id: str | None = Field(
            default=None, description="ID of the parent tab to nest the new tab under. Omit for a root-level tab.",
        ),
        icon_emoji: str | None = Field(default=None, description=f"{_EMOJI_DESC} Omit for the default tab icon."),
    ) -> AddDocumentTabResult:
        tlog = ToolLogger(logger, "add_document_tab")

        props, _ = style_with_fields({
            "title": title, "index": index, "parentTabId": parent_tab_id, "iconEmoji": icon_emoji,
        })
        try:
            resp = service.batch_update(document_id, [{"addDocumentTab": {"tabProperties": props}}])
            data = AddDocumentTabData(
                **resp,
                tabProperties=first_reply(resp, "addDocumentTab").get("tabProperties"),
            )
            tlog.success()
            return AddDocumentTabResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(AddDocumentTabResult, tlog, exc)

    @mcp.tool(
        name="delete_tab",
        description=(
            "DESTRUCTIVE — REQUIRES EXPLICIT USER CONFIRMATION BEFORE CALLING. "
            "Permanently deletes a tab from a document together with all of its child tabs and everything they "
            "contain, and returns the batch update reply. The deleted tabs are not returned and cannot be restored "
            "through this server, only by hand from the document's version history. "
            + DESTRUCTIVE_CONFIRM.format(what="which tab and which child tabs will be deleted with their content")
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True),
    )
    def delete_tab(
        document_id: str = Field(description=DOC_ID_DESC),
        tab_id: str = Field(description="ID of the tab to delete (from get_document_text or get_document)."),
    ) -> DeleteTabResult:
        tlog = ToolLogger(logger, "delete_tab")
        try:
            resp = service.batch_update(document_id, [{"deleteTab": {"tabId": tab_id}}])
            data = DeleteTabData(**resp)
            tlog.success()
            return DeleteTabResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(DeleteTabResult, tlog, exc)

    @mcp.tool(
        name="update_document_tab_properties",
        description=(
            "Updates a document tab's title, position among its siblings, parent tab or emoji icon, and returns "
            "the batch update reply. Only the properties you set are changed; others keep their current value. "
            "Tab changes are applied as normal edits; they cannot be made as suggestions. NOTE: this overwrites "
            "the set tab properties. " + HISTORY_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def update_document_tab_properties(
        document_id: str = Field(description=DOC_ID_DESC),
        tab_id: str = Field(description="ID of the tab to update (from get_document_text or get_document)."),
        title: str | None = Field(default=None, description="New user-visible name of the tab. Omit to leave unchanged."),
        index: int | None = Field(
            default=None, description="New zero-based position of the tab within its parent. Omit to leave unchanged.",
        ),
        parent_tab_id: str | None = Field(
            default=None, description="ID of the new parent tab to nest this tab under. Omit to leave unchanged.",
        ),
        icon_emoji: str | None = Field(default=None, description=f"{_EMOJI_DESC} Omit to leave unchanged."),
    ) -> UpdateDocumentTabPropertiesResult:
        tlog = ToolLogger(logger, "update_document_tab_properties")

        props, fields = style_with_fields({
            "title": title, "index": index, "parentTabId": parent_tab_id, "iconEmoji": icon_emoji,
        })
        if not fields:
            return _err(UpdateDocumentTabPropertiesResult, tlog, "VALIDATION_ERROR",
                        "Set at least one of `title`, `index`, `parent_tab_id`, `icon_emoji`", 400)

        request = {"updateDocumentTabProperties": {
            "tabProperties": {"tabId": tab_id, **props},
            "fields": fields,
        }}
        try:
            resp = service.batch_update(document_id, [request])
            data = UpdateDocumentTabPropertiesData(**resp)
            tlog.success()
            return UpdateDocumentTabPropertiesResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(UpdateDocumentTabPropertiesResult, tlog, exc)
