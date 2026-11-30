"""Schemas for the comments group."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ._base import ToolResult
from ._batch import COMMENT_UPDATE_STATE_DESC, WriteControlData


class HeadPostData(BaseModel):
    model_config = ConfigDict(extra="allow")

    postId: str | None = Field(default=None, description="Pass as `post_id` to update_comment_post.")


class CommentThreadData(BaseModel):
    model_config = ConfigDict(extra="allow")

    commentId: str | None = Field(default=None, description="Pass as `comment_id` to the comment tools.")
    anchorId: str | None = Field(
        default=None, description="ID of the comment anchor in the document; several threads can share one.",
    )
    headPost: HeadPostData | None = None
    status: str | None = Field(default=None, description="OPEN or RESOLVED.")
    plainTextQuote: str | None = None


class InsertCommentData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    writeControl: WriteControlData | None = None
    commentThread: CommentThreadData | None = Field(
        default=None, description="The created thread (from `replies[0].insertComment.commentThread`).",
    )
    replies: list[dict[str, Any]] = []
    commentUpdateState: str | None = Field(default=None, description=COMMENT_UPDATE_STATE_DESC)


class InsertCommentResult(ToolResult):
    data: InsertCommentData | None = None


class CommentPostData(BaseModel):
    model_config = ConfigDict(extra="allow")

    postId: str | None = Field(default=None, description="Pass as `post_id` to update_comment_post.")
    content: str | None = None
    commentAction: str | None = Field(default=None, description="RESOLVE or REOPEN when the post changed the thread status.")
    author: dict[str, Any] | None = None
    createTime: str | None = None


class AddCommentReplyData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    post: CommentPostData | None = Field(
        default=None, description="The created post (from `replies[0].addCommentReply.post`).",
    )
    replies: list[dict[str, Any]] = []
    commentUpdateState: str | None = Field(default=None, description=COMMENT_UPDATE_STATE_DESC)


class AddCommentReplyResult(ToolResult):
    data: AddCommentReplyData | None = None


class UpdateCommentPostData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    replies: list[dict[str, Any]] = []
    commentUpdateState: str | None = Field(default=None, description=COMMENT_UPDATE_STATE_DESC)


class UpdateCommentPostResult(ToolResult):
    data: UpdateCommentPostData | None = None


class DeleteCommentData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    replies: list[dict[str, Any]] = []
    commentUpdateState: str | None = Field(default=None, description=COMMENT_UPDATE_STATE_DESC)


class DeleteCommentResult(ToolResult):
    data: DeleteCommentData | None = None
