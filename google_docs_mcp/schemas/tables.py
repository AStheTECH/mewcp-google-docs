"""Schemas for the tables group."""

from ._base import ToolResult
from ._batch import EditReplyData


class InsertTableData(EditReplyData):
    pass


class InsertTableResult(ToolResult):
    data: InsertTableData | None = None


class InsertTableRowData(EditReplyData):
    pass


class InsertTableRowResult(ToolResult):
    data: InsertTableRowData | None = None


class DeleteTableRowData(EditReplyData):
    pass


class DeleteTableRowResult(ToolResult):
    data: DeleteTableRowData | None = None


class InsertTableColumnData(EditReplyData):
    pass


class InsertTableColumnResult(ToolResult):
    data: InsertTableColumnData | None = None


class DeleteTableColumnData(EditReplyData):
    pass


class DeleteTableColumnResult(ToolResult):
    data: DeleteTableColumnData | None = None


class MergeTableCellsData(EditReplyData):
    pass


class MergeTableCellsResult(ToolResult):
    data: MergeTableCellsData | None = None


class UpdateTableCellStyleData(EditReplyData):
    pass


class UpdateTableCellStyleResult(ToolResult):
    data: UpdateTableCellStyleData | None = None
