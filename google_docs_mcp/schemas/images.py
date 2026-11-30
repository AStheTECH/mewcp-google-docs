"""Schemas for the images group."""

from pydantic import Field

from ._base import ToolResult
from ._batch import EditReplyData


class InsertInlineImageData(EditReplyData):
    objectId: str | None = Field(
        default=None,
        description="ID of the created inline object (from `replies[0].insertInlineImage.objectId`).",
    )


class InsertInlineImageResult(ToolResult):
    data: InsertInlineImageData | None = None
