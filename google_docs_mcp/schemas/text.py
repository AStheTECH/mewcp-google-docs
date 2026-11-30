"""Schemas for the text group."""

from pydantic import Field

from ._base import ToolResult
from ._batch import EditReplyData


class InsertTextData(EditReplyData):
    pass


class InsertTextResult(ToolResult):
    data: InsertTextData | None = None


class DeleteContentRangeData(EditReplyData):
    pass


class DeleteContentRangeResult(ToolResult):
    data: DeleteContentRangeData | None = None


class ReplaceAllTextData(EditReplyData):
    occurrencesChanged: int | None = Field(
        default=None,
        description="Number of occurrences changed (from `replies[0].replaceAllText.occurrencesChanged`).",
    )


class ReplaceAllTextResult(ToolResult):
    data: ReplaceAllTextData | None = None


class UpdateTextStyleData(EditReplyData):
    pass


class UpdateTextStyleResult(ToolResult):
    data: UpdateTextStyleData | None = None


class UpdateParagraphStyleData(EditReplyData):
    pass


class UpdateParagraphStyleResult(ToolResult):
    data: UpdateParagraphStyleData | None = None


class CreateParagraphBulletsData(EditReplyData):
    pass


class CreateParagraphBulletsResult(ToolResult):
    data: CreateParagraphBulletsData | None = None


class InsertPageBreakData(EditReplyData):
    pass


class InsertPageBreakResult(ToolResult):
    data: InsertPageBreakData | None = None


class DeleteParagraphBulletsData(EditReplyData):
    pass


class DeleteParagraphBulletsResult(ToolResult):
    data: DeleteParagraphBulletsData | None = None
