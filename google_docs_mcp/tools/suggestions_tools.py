"""Suggestions group: accept_suggestion, reject_suggestion."""

import logging

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .. import service
from ..logging_utils import ToolLogger
from ..schemas.suggestions import (
    AcceptSuggestionData,
    AcceptSuggestionResult,
    RejectSuggestionData,
    RejectSuggestionResult,
)
from ._helpers import DOC_ID_DESC, HISTORY_NOTE, _handle_request_exc

logger = logging.getLogger("google-docs-mcp.tools.suggestions")

_SUGGESTION_ID_DESC = (
    "ID of the suggestion, from `suggestedInsertionIds` / `suggestedDeletionIds` in get_document with "
    "suggestions_view_mode SUGGESTIONS_INLINE, or from `createdSuggestionIds` of an edit made with write_mode SUGGEST."
)
_CHECK_STATE = "Check commentUpdateState: the change can commit while the suggestion thread fails to save."


def register_suggestions_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="accept_suggestion",
        description=(
            "Accepts a suggestion, applying the suggested change to the document, and returns the batch update "
            "reply with the accepted IDs in suggestionResponses[].acceptedSuggestionIds. Fails with 403 if the "
            "requesting user does not have edit access to the document. " + _CHECK_STATE
            + " NOTE: this overwrites the suggested range with the suggested change. " + HISTORY_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def accept_suggestion(
        document_id: str = Field(description=DOC_ID_DESC),
        suggestion_id: str = Field(description=_SUGGESTION_ID_DESC),
    ) -> AcceptSuggestionResult:
        tlog = ToolLogger(logger, "accept_suggestion")
        try:
            resp = service.batch_update(document_id, [{"acceptSuggestion": {"suggestionId": suggestion_id}}])
            data = AcceptSuggestionData(**resp)
            tlog.success()
            return AcceptSuggestionResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(AcceptSuggestionResult, tlog, exc)

    @mcp.tool(
        name="reject_suggestion",
        description=(
            "Rejects a suggestion, discarding the suggested change, and returns the batch update reply with the "
            "rejected IDs in suggestionResponses[].rejectedSuggestionIds. Fails with 403 if the requesting user "
            "has no edit access to the document and is not the suggestion's author. " + _CHECK_STATE
            + " NOTE: this discards the suggested change. " + HISTORY_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def reject_suggestion(
        document_id: str = Field(description=DOC_ID_DESC),
        suggestion_id: str = Field(description=_SUGGESTION_ID_DESC),
    ) -> RejectSuggestionResult:
        tlog = ToolLogger(logger, "reject_suggestion")
        try:
            resp = service.batch_update(document_id, [{"rejectSuggestion": {"suggestionId": suggestion_id}}])
            data = RejectSuggestionData(**resp)
            tlog.success()
            return RejectSuggestionResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(RejectSuggestionResult, tlog, exc)
