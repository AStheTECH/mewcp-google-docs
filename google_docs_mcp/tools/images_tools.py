"""Images group: insert_inline_image."""

import logging
from typing import Any, Literal

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .. import service
from ..logging_utils import ToolLogger
from ..schemas.images import InsertInlineImageData, InsertInlineImageResult
from ._helpers import (
    DOC_ID_DESC,
    INDEX_DESC,
    LOCATION_SEGMENT_DESC,
    LOCATION_TAB_DESC,
    REQUIRED_REVISION_DESC,
    UPDATE_NOTE,
    WRITE_MODE_DESC,
    _err,
    _handle_request_exc,
    dimension,
    first_reply,
    insert_location,
    location_choice_error,
    write_control,
)

logger = logging.getLogger("google-docs-mcp.tools.images")

_MAX_URI_BYTES = 2048


def register_images_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="insert_inline_image",
        description=(
            "Inserts an image from a public URL as an inline object at a UTF-16 index, or at the end of the body, "
            "a header or footer with at_end, and returns the new objectId with the batch update reply. The image "
            "is fetched once and a copy is stored in the document. It must be PNG, JPEG or GIF, under 50 MB and at "
            "most 25 megapixels, and the URL must be publicly accessible and at most 2 KB long. The image must go "
            "inside an existing paragraph and cannot go inside a footnote or equation. NOTE: this changes the "
            "document's content at that position. " + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def insert_inline_image(
        document_id: str = Field(description=DOC_ID_DESC),
        uri: str = Field(
            description="Publicly accessible image URL, at most 2 KB. PNG, JPEG or GIF, under 50 MB, at most "
            "25 megapixels. The URL is saved with the image.",
        ),
        width_pt: float | None = Field(
            default=None,
            description="Display width in points. With only one dimension set the other keeps the aspect ratio; "
            "with both, the image is scaled to fit inside them keeping its aspect ratio. Omit both for a size "
            "based on the image's resolution.",
        ),
        height_pt: float | None = Field(
            default=None,
            description="Display height in points. Same sizing rules as width_pt. Omit both for a size based on "
            "the image's resolution.",
        ),
        index: int | None = Field(default=None, description=INDEX_DESC),
        at_end: bool = Field(
            default=False,
            description="Insert at the end of the body, header or footer instead of at `index`. Set exactly one "
            "of `index` / `at_end`.",
        ),
        tab_id: str | None = Field(default=None, description=LOCATION_TAB_DESC),
        segment_id: str | None = Field(default=None, description=LOCATION_SEGMENT_DESC),
        write_mode: Literal["EDIT", "SUGGEST"] = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> InsertInlineImageResult:
        tlog = ToolLogger(logger, "insert_inline_image")

        if msg := location_choice_error(index, at_end):
            return _err(InsertInlineImageResult, tlog, "VALIDATION_ERROR", msg, 400)
        if len(uri.encode("utf-8")) > _MAX_URI_BYTES:
            return _err(InsertInlineImageResult, tlog, "VALIDATION_ERROR", "`uri` must be at most 2 KB", 400)

        body: dict[str, Any] = {"uri": uri, **insert_location(index, at_end, tab_id, segment_id)}
        size = {}
        if width_pt is not None:
            size["width"] = dimension(width_pt)
        if height_pt is not None:
            size["height"] = dimension(height_pt)
        if size:
            body["objectSize"] = size

        try:
            resp = service.batch_update(
                document_id, [{"insertInlineImage": body}], write_control(write_mode, required_revision_id),
            )
            data = InsertInlineImageData(
                **resp, objectId=first_reply(resp, "insertInlineImage").get("objectId"),
            )
            tlog.success()
            return InsertInlineImageResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(InsertInlineImageResult, tlog, exc)
