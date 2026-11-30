"""Headers and footers group: create_header, create_footer."""

import logging
from typing import Any

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .. import service
from ..logging_utils import ToolLogger
from ..schemas.headers_footers import (
    CreateFooterData,
    CreateFooterResult,
    CreateHeaderData,
    CreateHeaderResult,
)
from ._helpers import DOC_ID_DESC, _err, _handle_request_exc, first_reply, location

logger = logging.getLogger("google-docs-mcp.tools.headers_footers")

_TAB_DESC = (
    "ID of the tab that contains the section break. Needs section_break_index (pass 0 to target that tab's "
    "document style). Omit to use the first tab."
)


def _request(kind: str, section_break_index: int | None, tab_id: str | None) -> dict[str, Any]:
    body: dict[str, Any] = {"type": "DEFAULT"}
    if section_break_index is not None:
        body["sectionBreakLocation"] = location(section_break_index, tab_id)
    return {kind: body}


def register_headers_footers_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="create_header",
        description=(
            "Creates an empty default header and applies it to the section that begins at the given section break, "
            "or to the whole document style when no section break (or the first one) is given, and returns the new "
            "headerId. Fails with 400 if that section or document already has a default header. Write into it "
            "with insert_text using segment_id = headerId and at_end = true."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def create_header(
        document_id: str = Field(description=DOC_ID_DESC),
        section_break_index: int | None = Field(
            default=None,
            description="Index of the section break that begins the section the header belongs to. Omit, or "
            "give the first section break, to apply it to the document style.",
        ),
        tab_id: str | None = Field(default=None, description=_TAB_DESC),
    ) -> CreateHeaderResult:
        tlog = ToolLogger(logger, "create_header")

        if tab_id is not None and section_break_index is None:
            return _err(CreateHeaderResult, tlog, "VALIDATION_ERROR",
                        "`tab_id` needs `section_break_index` (use 0 for the tab's document style)", 400)

        try:
            resp = service.batch_update(document_id, [_request("createHeader", section_break_index, tab_id)])
            data = CreateHeaderData(**resp, headerId=first_reply(resp, "createHeader").get("headerId"))
            tlog.success()
            return CreateHeaderResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(CreateHeaderResult, tlog, exc)

    @mcp.tool(
        name="create_footer",
        description=(
            "Creates an empty default footer and applies it to the section after the given section break, or to "
            "the whole document style when no section break (or the first one) is given, and returns the new "
            "footerId. Fails with 400 if that section or document already has a default footer. Write into it "
            "with insert_text using segment_id = footerId and at_end = true."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def create_footer(
        document_id: str = Field(description=DOC_ID_DESC),
        section_break_index: int | None = Field(
            default=None,
            description="Index of the section break immediately before the section the footer belongs to. Omit, "
            "or give the first section break, to apply it to the document style.",
        ),
        tab_id: str | None = Field(default=None, description=_TAB_DESC),
    ) -> CreateFooterResult:
        tlog = ToolLogger(logger, "create_footer")

        if tab_id is not None and section_break_index is None:
            return _err(CreateFooterResult, tlog, "VALIDATION_ERROR",
                        "`tab_id` needs `section_break_index` (use 0 for the tab's document style)", 400)

        try:
            resp = service.batch_update(document_id, [_request("createFooter", section_break_index, tab_id)])
            data = CreateFooterData(**resp, footerId=first_reply(resp, "createFooter").get("footerId"))
            tlog.success()
            return CreateFooterResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(CreateFooterResult, tlog, exc)
