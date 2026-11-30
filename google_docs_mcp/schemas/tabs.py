"""Schemas for the tabs group."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ._base import ToolResult


class TabPropertiesData(BaseModel):
    model_config = ConfigDict(extra="allow")

    tabId: str | None = Field(default=None, description="Immutable tab ID. Pass as `tab_id` on the edit tools.")
    title: str | None = None
    index: int | None = None
    parentTabId: str | None = Field(default=None, description="Empty or absent for a root-level tab.")
    nestingLevel: int | None = Field(default=None, description="Depth of the tab; root-level tabs are 0.")


class AddDocumentTabData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    tabProperties: TabPropertiesData | None = Field(
        default=None, description="Properties of the new tab (from `replies[0].addDocumentTab.tabProperties`).",
    )
    replies: list[dict[str, Any]] = []


class AddDocumentTabResult(ToolResult):
    data: AddDocumentTabData | None = None


class DeleteTabData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    replies: list[dict[str, Any]] = []


class DeleteTabResult(ToolResult):
    data: DeleteTabData | None = None


class UpdateDocumentTabPropertiesData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    replies: list[dict[str, Any]] = []


class UpdateDocumentTabPropertiesResult(ToolResult):
    data: UpdateDocumentTabPropertiesData | None = None
