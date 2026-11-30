"""Comments group: insert_comment, add_comment_reply, update_comment_post, delete_comment."""

import logging
from typing import Any, Literal

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .. import service
from ..logging_utils import ToolLogger
from ..schemas.comments import (
    AddCommentReplyData,
    AddCommentReplyResult,
    DeleteCommentData,
    DeleteCommentResult,
    InsertCommentData,
    InsertCommentResult,
    UpdateCommentPostData,
    UpdateCommentPostResult,
)
from ._helpers import (
    DESTRUCTIVE_CONFIRM,
    DOC_ID_DESC,
    END_INDEX_DESC,
    HISTORY_NOTE,
    RANGE_SEGMENT_DESC,
    RANGE_TAB_DESC,
    REQUIRED_REVISION_DESC,
    START_INDEX_DESC,
    _compact,
    _err,
    _handle_request_exc,
    doc_range,
    first_reply,
    range_error,
    write_control,
)

logger = logging.getLogger("google-docs-mcp.tools.comments")

_MAX_TEXT = 2048
_CHECK_STATE = (
    "Check commentUpdateState: ALL_FAILED_UNKNOWN_REASON means the comment change was not saved."
)


def _too_long(value: str | None) -> bool:
    return value is not None and len(value.encode("utf-8")) > _MAX_TEXT


def _thread_choice_error(comment_id: str | None, suggestion_id: str | None) -> str | None:
    if comment_id and suggestion_id:
        return "Set exactly one of `comment_id` or `suggestion_id`, not both"
    if not comment_id and not suggestion_id:
        return "Set exactly one of `comment_id` or `suggestion_id`"
    return None


def register_comments_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="insert_comment",
        description=(
            "Adds a new comment thread anchored to a UTF-16 index range of a document, optionally assigned to a "
            "user by email, and returns the created thread (commentId, anchorId, headPost.postId, status, "
            "plainTextQuote) with the batch update reply. Content is plain text, non-empty and at most 2048 UTF-8 "
            "bytes, and behaves like a comment made in the Docs editor (formatting, notifications). " + _CHECK_STATE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def insert_comment(
        document_id: str = Field(description=DOC_ID_DESC),
        content: str = Field(description="Comment text, as plain text. Non-empty, at most 2048 UTF-8 bytes."),
        start_index: int = Field(description=START_INDEX_DESC),
        end_index: int = Field(description=END_INDEX_DESC),
        tab_id: str | None = Field(default=None, description=RANGE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=RANGE_SEGMENT_DESC),
        assignee_email: str | None = Field(
            default=None,
            description="Email address to assign the comment to, at most 2048 UTF-8 bytes. Omit for an "
            "unassigned comment.",
        ),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> InsertCommentResult:
        tlog = ToolLogger(logger, "insert_comment")

        if not content:
            return _err(InsertCommentResult, tlog, "VALIDATION_ERROR", "`content` must not be empty", 400)
        if _too_long(content) or _too_long(assignee_email):
            return _err(InsertCommentResult, tlog, "VALIDATION_ERROR",
                        "`content` and `assignee_email` must be at most 2048 UTF-8 bytes", 400)
        if msg := range_error(start_index, end_index):
            return _err(InsertCommentResult, tlog, "VALIDATION_ERROR", msg, 400)

        request = {"insertComment": _compact({
            "content": content,
            "assigneeEmailAddress": assignee_email,
            "range": doc_range(start_index, end_index, tab_id, segment_id),
        })}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(required_revision_id=required_revision_id),
            )
            data = InsertCommentData(
                **resp, commentThread=first_reply(resp, "insertComment").get("commentThread"),
            )
            tlog.success()
            return InsertCommentResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(InsertCommentResult, tlog, exc)

    @mcp.tool(
        name="add_comment_reply",
        description=(
            "Adds a reply post to an existing comment thread or suggestion thread, and returns the created post "
            "(postId, content, commentAction, author, createTime) with the batch update reply. On a comment thread "
            "the reply can also resolve or reopen it (comment_action, no content needed) or reassign it "
            "(assignee_email, only when the thread's head post already has an assignee). Content is plain text, at "
            "most 2048 UTF-8 bytes, and behaves like a reply made in the Docs editor. " + _CHECK_STATE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def add_comment_reply(
        document_id: str = Field(description=DOC_ID_DESC),
        comment_id: str | None = Field(
            default=None,
            description="ID of the comment thread to reply to (from insert_comment or get_document comments). "
            "Set exactly one of `comment_id` / `suggestion_id`.",
        ),
        suggestion_id: str | None = Field(
            default=None,
            description="ID of the suggestion thread to reply to. Set exactly one of `comment_id` / `suggestion_id`.",
        ),
        content: str | None = Field(
            default=None,
            description="Reply text, as plain text, at most 2048 UTF-8 bytes. Must be non-empty unless "
            "comment_action is RESOLVE or REOPEN.",
        ),
        comment_action: Literal["RESOLVE", "REOPEN"] | None = Field(
            default=None,
            description="Resolve or reopen the comment thread with this post. Comment threads only. Omit for a "
            "plain reply.",
        ),
        assignee_email: str | None = Field(
            default=None,
            description="Email of the user to newly assign the thread to, at most 2048 UTF-8 bytes. Only for a "
            "comment thread whose head post already has an assignee, and not together with comment_action. Omit "
            "to keep the current assignee.",
        ),
    ) -> AddCommentReplyResult:
        tlog = ToolLogger(logger, "add_comment_reply")

        if msg := _thread_choice_error(comment_id, suggestion_id):
            return _err(AddCommentReplyResult, tlog, "VALIDATION_ERROR", msg, 400)
        if comment_action is None and not content:
            return _err(AddCommentReplyResult, tlog, "VALIDATION_ERROR",
                        "`content` must be non-empty unless `comment_action` is RESOLVE or REOPEN", 400)
        if comment_action is not None and suggestion_id:
            return _err(AddCommentReplyResult, tlog, "VALIDATION_ERROR",
                        "`comment_action` applies to comment threads only", 400)
        if assignee_email is not None and (comment_action is not None or suggestion_id):
            return _err(AddCommentReplyResult, tlog, "VALIDATION_ERROR",
                        "`assignee_email` cannot be used with `comment_action` or on a suggestion thread", 400)
        if _too_long(content) or _too_long(assignee_email):
            return _err(AddCommentReplyResult, tlog, "VALIDATION_ERROR",
                        "`content` and `assignee_email` must be at most 2048 UTF-8 bytes", 400)

        request = {"addCommentReply": _compact({
            "commentId": comment_id,
            "suggestionId": suggestion_id,
            "post": _compact({
                "content": content or None,
                "commentAction": comment_action,
                "assigneeEmail": assignee_email,
            }),
        })}
        try:
            resp = service.batch_update(document_id, [request])
            data = AddCommentReplyData(**resp, post=first_reply(resp, "addCommentReply").get("post"))
            tlog.success()
            return AddCommentReplyResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(AddCommentReplyResult, tlog, exc)

    @mcp.tool(
        name="update_comment_post",
        description=(
            "Replaces the text of one post (head post or reply) in a comment thread or suggestion thread, and "
            "returns the batch update reply. Fails with 400 if the requesting user is not the post's author or the "
            "post is the head post of a suggestion thread. Content is plain text, non-empty, at most 2048 UTF-8 "
            "bytes. " + _CHECK_STATE + " NOTE: this overwrites the post's current text. " + HISTORY_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def update_comment_post(
        document_id: str = Field(description=DOC_ID_DESC),
        post_id: str = Field(description="ID of the post to update (headPost.postId or a reply's postId)."),
        content: str = Field(description="New post text, as plain text. Non-empty, at most 2048 UTF-8 bytes."),
        comment_id: str | None = Field(
            default=None,
            description="ID of the comment thread the post belongs to. Set exactly one of `comment_id` / "
            "`suggestion_id`.",
        ),
        suggestion_id: str | None = Field(
            default=None,
            description="ID of the suggestion thread the post belongs to. Set exactly one of `comment_id` / "
            "`suggestion_id`.",
        ),
    ) -> UpdateCommentPostResult:
        tlog = ToolLogger(logger, "update_comment_post")

        if msg := _thread_choice_error(comment_id, suggestion_id):
            return _err(UpdateCommentPostResult, tlog, "VALIDATION_ERROR", msg, 400)
        if not content:
            return _err(UpdateCommentPostResult, tlog, "VALIDATION_ERROR", "`content` must not be empty", 400)
        if _too_long(content):
            return _err(UpdateCommentPostResult, tlog, "VALIDATION_ERROR",
                        "`content` must be at most 2048 UTF-8 bytes", 400)

        request: dict[str, Any] = {"updateCommentPost": _compact({
            "commentId": comment_id,
            "suggestionId": suggestion_id,
            "postId": post_id,
            "content": content,
        })}
        try:
            resp = service.batch_update(document_id, [request])
            data = UpdateCommentPostData(**resp)
            tlog.success()
            return UpdateCommentPostResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(UpdateCommentPostResult, tlog, exc)

    @mcp.tool(
        name="delete_comment",
        description=(
            "DESTRUCTIVE — REQUIRES EXPLICIT USER CONFIRMATION BEFORE CALLING. "
            "Permanently deletes a comment thread, including its head post and every reply, and returns the batch "
            "update reply. Only the author of the thread's head post can delete it; anyone else gets 400. To close "
            "a thread without deleting it, use add_comment_reply with comment_action RESOLVE. The deleted thread "
            "is not returned and cannot be restored through this server. " + _CHECK_STATE + " "
            + DESTRUCTIVE_CONFIRM.format(what="which comment thread and how many replies will be deleted")
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True),
    )
    def delete_comment(
        document_id: str = Field(description=DOC_ID_DESC),
        comment_id: str = Field(description="ID of the comment thread to delete."),
    ) -> DeleteCommentResult:
        tlog = ToolLogger(logger, "delete_comment")
        try:
            resp = service.batch_update(document_id, [{"deleteComment": {"commentId": comment_id}}])
            data = DeleteCommentData(**resp)
            tlog.success()
            return DeleteCommentResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(DeleteCommentResult, tlog, exc)
