"""Schemas for the suggestions group."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ._base import ToolResult
from ._batch import COMMENT_UPDATE_STATE_DESC, SuggestionResponseData


class AcceptSuggestionData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    replies: list[dict[str, Any]] = []
    suggestionResponses: list[SuggestionResponseData] | None = Field(
        default=None, description="`acceptedSuggestionIds` lists the suggestions accepted by this call.",
    )
    commentUpdateState: str | None = Field(default=None, description=COMMENT_UPDATE_STATE_DESC)


class AcceptSuggestionResult(ToolResult):
    data: AcceptSuggestionData | None = None


class RejectSuggestionData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    replies: list[dict[str, Any]] = []
    suggestionResponses: list[SuggestionResponseData] | None = Field(
        default=None, description="`rejectedSuggestionIds` lists the suggestions rejected by this call.",
    )
    commentUpdateState: str | None = Field(default=None, description=COMMENT_UPDATE_STATE_DESC)


class RejectSuggestionResult(ToolResult):
    data: RejectSuggestionData | None = None
