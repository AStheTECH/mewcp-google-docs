"""Schemas for the documents group: get_document, get_document_text, create_document, batch_update_document."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_serializer

from ._base import ToolResult
from ._batch import COMMENT_UPDATE_STATE_DESC, SuggestionResponseData, WriteControlData


# --- get_document ---

class TabPropertiesData(BaseModel):
    model_config = ConfigDict(extra="allow")

    tabId: str | None = Field(default=None, description="Immutable tab ID. Pass as `tab_id` on the edit tools.")
    title: str | None = None
    index: int | None = None
    parentTabId: str | None = None
    nestingLevel: int | None = None


class DocumentTabData(BaseModel):
    model_config = ConfigDict(extra="allow")

    body: dict[str, Any] | None = None
    headers: dict[str, dict[str, Any]] | None = Field(
        default=None, description="Headers keyed by header ID. Pass the ID as `segment_id`.",
    )
    footers: dict[str, dict[str, Any]] | None = Field(
        default=None, description="Footers keyed by footer ID. Pass the ID as `segment_id`.",
    )
    inlineObjects: dict[str, dict[str, Any]] | None = None
    lists: dict[str, dict[str, Any]] | None = None


class TabData(BaseModel):
    model_config = ConfigDict(extra="allow")

    tabProperties: TabPropertiesData | None = None
    childTabs: list["TabData"] = []
    documentTab: DocumentTabData | None = None


class PostData(BaseModel):
    model_config = ConfigDict(extra="allow")

    postId: str | None = None
    content: str | None = None


class CommentThreadData(BaseModel):
    model_config = ConfigDict(extra="allow")

    commentId: str | None = Field(default=None, description="Pass as `comment_id` to the comment tools.")
    status: str | None = Field(default=None, description="STATUS_UNSPECIFIED, OPEN or RESOLVED.")
    plainTextQuote: str | None = None
    headPost: PostData | None = None
    replies: list[PostData] = []


class SuggestionThreadData(BaseModel):
    model_config = ConfigDict(extra="allow")

    suggestionId: str | None = Field(default=None, description="Pass as `suggestion_id` to the suggestion tools.")
    status: str | None = Field(default=None, description="STATUS_UNSPECIFIED, OPEN, ACCEPTED or REJECTED.")
    summaryText: str | None = None


class GetDocumentData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    title: str | None = None
    revisionId: str | None = Field(
        default=None, description="Opaque revision ID. Pass as `required_revision_id` on the edit tools.",
    )
    suggestionsViewMode: str | None = None
    commentsViewMode: str | None = None
    tabs: list[TabData] = []
    comments: list[CommentThreadData] | None = None
    suggestions: list[SuggestionThreadData] | None = None


class GetDocumentResult(ToolResult):
    data: GetDocumentData | None = None


# --- get_document_text ---

_OPTIONAL_PARAGRAPH_KEYS = ("listId", "tableStartIndex", "rowIndex", "columnIndex")


class TextParagraphData(BaseModel):
    model_config = ConfigDict(extra="allow")

    startIndex: int
    endIndex: int = Field(description="Exclusive end index.")
    text: str = Field(
        description="Paragraph text, newline included. Non-text elements are U+FFFC repeated to their "
        "own length, so startIndex + UTF-16 offset in text is the document index.",
    )
    style: str | None = Field(default=None, description="Named style type, e.g. NORMAL_TEXT, HEADING_1.")
    listId: str | None = Field(default=None, description="Present only for list items.")
    tableStartIndex: int | None = Field(
        default=None, description="Start index of the enclosing table; present only inside tables. Pass as `table_start_index`.",
    )
    rowIndex: int | None = Field(default=None, description="Zero-based row of the enclosing cell; present only inside tables.")
    columnIndex: int | None = Field(default=None, description="Zero-based column of the enclosing cell; present only inside tables.")

    @model_serializer(mode="wrap")
    def _omit_absent(self, handler):
        data = handler(self)
        for key in _OPTIONAL_PARAGRAPH_KEYS:
            if data.get(key) is None:
                data.pop(key, None)
        return data


class TextMergedCellData(BaseModel):
    rowIndex: int = Field(description="Zero-based row of the merged cell's head (upper-left) cell.")
    columnIndex: int = Field(description="Zero-based column of the merged cell's head (upper-left) cell.")
    rowSpan: int
    columnSpan: int


class TextTableData(BaseModel):
    model_config = ConfigDict(extra="allow")

    startIndex: int = Field(description="Pass as `table_start_index` to the table tools.")
    rows: int
    columns: int
    mergedCells: list[TextMergedCellData] = Field(
        default=[],
        description="Merged cells, by head cell and span. The other cells a merge covers still appear in "
        "`paragraphs` as empty cells; write into the head cell.",
    )


class TextHeaderData(BaseModel):
    model_config = ConfigDict(extra="allow")

    headerId: str = Field(description="Pass as `segment_id`.")
    text: str


class TextFooterData(BaseModel):
    model_config = ConfigDict(extra="allow")

    footerId: str = Field(description="Pass as `segment_id`.")
    text: str


class TextTabData(BaseModel):
    model_config = ConfigDict(extra="allow")

    tabId: str | None = None
    title: str | None = None
    parentTabId: str = Field(default="", description="Empty for root-level tabs.")
    paragraphs: list[TextParagraphData] = []
    tables: list[TextTableData] = []
    headers: list[TextHeaderData] = []
    footers: list[TextFooterData] = []


class GetDocumentTextData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    title: str | None = None
    revisionId: str | None = Field(
        default=None, description="Pass as `required_revision_id` on edit tools so an edit fails instead of landing at a stale index.",
    )
    tabs: list[TextTabData] = []


class GetDocumentTextResult(ToolResult):
    data: GetDocumentTextData | None = None


# --- create_document ---

class CreatedTabData(BaseModel):
    tabId: str | None = Field(default=None, description="Pass as `tab_id` on the edit tools.")
    title: str | None = None
    index: int | None = None


class CreateDocumentData(BaseModel):
    documentId: str = Field(description="Pass as `document_id` to the edit tools.")
    title: str | None = None
    revisionId: str | None = Field(
        default=None, description="Pass as `required_revision_id` on the first edit.",
    )
    tabs: list[CreatedTabData] = Field(
        default=[], description="The new document's tabs; a new document has one tab with an empty body.",
    )


class CreateDocumentResult(ToolResult):
    data: CreateDocumentData | None = None


# --- batch_update_document ---

class BatchUpdateDocumentData(BaseModel):
    model_config = ConfigDict(extra="allow")

    documentId: str
    replies: list[dict[str, Any]] = Field(
        default=[], description="One reply per request, in request order; some request types reply with `{}`.",
    )
    writeControl: WriteControlData | None = None
    suggestionResponses: list[SuggestionResponseData] | None = Field(
        default=None,
        description="One entry per request, in request order; null when no request created, accepted or "
        "rejected a suggestion.",
    )
    commentUpdateState: str | None = Field(default=None, description=COMMENT_UPDATE_STATE_DESC)


class BatchUpdateDocumentResult(ToolResult):
    data: BatchUpdateDocumentData | None = None
