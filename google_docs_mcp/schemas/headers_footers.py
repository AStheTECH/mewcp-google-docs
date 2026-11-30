"""Schemas for the headers_footers group."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ._base import ToolResult


class CreateHeaderData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    headerId: str | None = Field(
        default=None,
        description="ID of the created header (from `replies[0].createHeader.headerId`). Pass as `segment_id` "
        "to insert_text to write into it.",
    )
    replies: list[dict[str, Any]] = []


class CreateHeaderResult(ToolResult):
    data: CreateHeaderData | None = None


class CreateFooterData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    footerId: str | None = Field(
        default=None,
        description="ID of the created footer (from `replies[0].createFooter.footerId`). Pass as `segment_id` "
        "to insert_text to write into it.",
    )
    replies: list[dict[str, Any]] = []


class CreateFooterResult(ToolResult):
    data: CreateFooterData | None = None
