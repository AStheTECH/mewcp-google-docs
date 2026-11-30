"""Shared documents.batchUpdate reply models; group modules subclass these per tool."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WriteControlData(BaseModel):
    model_config = ConfigDict(extra="allow")

    requiredRevisionId: str | None = Field(
        default=None,
        description="Revision ID of the document after the update. Pass as `required_revision_id` on the next edit.",
    )
    targetRevisionId: str | None = None


class SuggestionResponseData(BaseModel):
    model_config = ConfigDict(extra="allow")

    createdSuggestionIds: list[str] | None = None
    acceptedSuggestionIds: list[str] | None = None
    rejectedSuggestionIds: list[str] | None = None
    deletedSuggestionIds: list[str] | None = None
    updatedSummarySuggestionIds: list[str] | None = None


COMMENT_UPDATE_STATE_DESC = (
    "Whether comment updates were saved: COMMENT_UPDATE_STATE_UNSPECIFIED, NO_UPDATES_REQUESTED, "
    "ALL_SAVED or ALL_FAILED_UNKNOWN_REASON. The document change can commit while the comment "
    "or suggestion thread fails to save, so check this field."
)


class EditReplyData(BaseModel):
    """Reply shape of a single-request edit sent with writeControl."""

    model_config = ConfigDict(extra="allow")

    documentId: str
    writeControl: WriteControlData | None = None
    replies: list[dict[str, Any]] = []
    suggestionResponses: list[SuggestionResponseData] | None = Field(
        default=None,
        description="Populated when `write_mode` is SUGGEST, null otherwise; `createdSuggestionIds` feed "
        "accept_suggestion / reject_suggestion.",
    )
