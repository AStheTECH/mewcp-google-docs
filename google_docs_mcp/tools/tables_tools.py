"""Tables group: insert_table, insert_table_row, delete_table_row, insert_table_column,
delete_table_column, merge_table_cells, update_table_cell_style."""

import logging
from typing import Any, Literal

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .. import service
from ..logging_utils import ToolLogger
from ..schemas.tables import (
    DeleteTableColumnData,
    DeleteTableColumnResult,
    DeleteTableRowData,
    DeleteTableRowResult,
    InsertTableColumnData,
    InsertTableColumnResult,
    InsertTableData,
    InsertTableResult,
    InsertTableRowData,
    InsertTableRowResult,
    MergeTableCellsData,
    MergeTableCellsResult,
    UpdateTableCellStyleData,
    UpdateTableCellStyleResult,
)
from ._helpers import (
    COLUMN_INDEX_DESC,
    DESTRUCTIVE_CONFIRM,
    DOC_ID_DESC,
    HEX_COLOR_HINT,
    INDEX_DESC,
    LOCATION_SEGMENT_DESC,
    LOCATION_TAB_DESC,
    REQUIRED_REVISION_DESC,
    ROW_INDEX_DESC,
    TABLE_START_DESC,
    UPDATE_NOTE,
    WRITE_MODE_DESC,
    _compact,
    _err,
    _handle_request_exc,
    dimension,
    hex_color,
    hex_color_error,
    insert_location,
    location,
    location_choice_error,
    table_cell_location,
    write_control,
)

logger = logging.getLogger("google-docs-mcp.tools.tables")

WriteMode = Literal["EDIT", "SUGGEST"]
TABLE_TAB_DESC = (
    "ID of the tab that contains the table. Omit to use the first tab; in a single-tab document a "
    "provided ID must match that tab."
)
TABLE_SEGMENT_DESC = "ID of the header, footer or footnote that contains the table. Omit for the document body."
_BORDER_SIDES = ("borderTop", "borderBottom", "borderLeft", "borderRight")


def register_tables_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="insert_table",
        description=(
            "Inserts an empty table with the given rows and columns at a UTF-16 index, or at the end of the body, "
            "a header or footer with at_end, and returns the batch update reply. With `index`, a newline is "
            "inserted before the table, so the new table starts at index + 1; with at_end, it starts at what was "
            "the endIndex of the segment's last paragraph. Read `tables[].startIndex` from get_document_text "
            "before using the table tools. The table must go inside an existing paragraph (not at another "
            "table's start index) and cannot go inside a footnote or equation. NOTE: this changes the document's "
            "content at that position. " + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def insert_table(
        document_id: str = Field(description=DOC_ID_DESC),
        rows: int = Field(description="Number of rows in the table."),
        columns: int = Field(description="Number of columns in the table."),
        index: int | None = Field(default=None, description=INDEX_DESC),
        at_end: bool = Field(
            default=False,
            description="Insert at the end of the body, header or footer instead of at `index`. Set exactly "
            "one of `index` / `at_end`.",
        ),
        tab_id: str | None = Field(default=None, description=LOCATION_TAB_DESC),
        segment_id: str | None = Field(default=None, description=LOCATION_SEGMENT_DESC),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> InsertTableResult:
        tlog = ToolLogger(logger, "insert_table")

        if msg := location_choice_error(index, at_end):
            return _err(InsertTableResult, tlog, "VALIDATION_ERROR", msg, 400)
        if rows < 1 or columns < 1:
            return _err(InsertTableResult, tlog, "VALIDATION_ERROR", "`rows` and `columns` must be at least 1", 400)

        request = {"insertTable": {
            "rows": rows, "columns": columns, **insert_location(index, at_end, tab_id, segment_id),
        }}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = InsertTableData(**resp)
            tlog.success()
            return InsertTableResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(InsertTableResult, tlog, exc)

    @mcp.tool(
        name="insert_table_row",
        description=(
            "Inserts an empty row above or below the row of a reference cell (above or below the whole merged "
            "cell if it is merged) in the table starting at table_start_index, and returns the batch update "
            "reply. NOTE: this changes the table's structure and shifts later indexes. " + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def insert_table_row(
        document_id: str = Field(description=DOC_ID_DESC),
        table_start_index: int = Field(description=TABLE_START_DESC),
        row_index: int = Field(description=f"Row of the reference cell. {ROW_INDEX_DESC}"),
        column_index: int = Field(default=0, description=f"Column of the reference cell. {COLUMN_INDEX_DESC} Defaults to 0."),
        tab_id: str | None = Field(default=None, description=TABLE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=TABLE_SEGMENT_DESC),
        insert_below: bool = Field(
            default=False, description="True inserts below the reference cell's row; false inserts above. Defaults to false.",
        ),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> InsertTableRowResult:
        tlog = ToolLogger(logger, "insert_table_row")

        request = {"insertTableRow": {
            "tableCellLocation": table_cell_location(table_start_index, row_index, column_index, tab_id, segment_id),
            "insertBelow": insert_below,
        }}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = InsertTableRowData(**resp)
            tlog.success()
            return InsertTableRowResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(InsertTableRowResult, tlog, exc)

    @mcp.tool(
        name="delete_table_row",
        description=(
            "DESTRUCTIVE — REQUIRES EXPLICIT USER CONFIRMATION BEFORE CALLING. "
            "Permanently deletes the row a reference cell spans, with all its content, from the table starting at "
            "table_start_index, and returns the batch update reply. If the cell is merged across several rows, all "
            "of those rows are deleted; if no rows remain, the whole table is deleted. The deleted content is not "
            "returned and cannot be restored through this server, only by hand from the document's version "
            "history. " + DESTRUCTIVE_CONFIRM.format(what="which table row and its content will be deleted")
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True),
    )
    def delete_table_row(
        document_id: str = Field(description=DOC_ID_DESC),
        table_start_index: int = Field(description=TABLE_START_DESC),
        row_index: int = Field(description=f"Row of the reference cell; the row it spans is deleted. {ROW_INDEX_DESC}"),
        column_index: int = Field(default=0, description=f"Column of the reference cell. {COLUMN_INDEX_DESC} Defaults to 0."),
        tab_id: str | None = Field(default=None, description=TABLE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=TABLE_SEGMENT_DESC),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> DeleteTableRowResult:
        tlog = ToolLogger(logger, "delete_table_row")

        request = {"deleteTableRow": {
            "tableCellLocation": table_cell_location(table_start_index, row_index, column_index, tab_id, segment_id),
        }}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = DeleteTableRowData(**resp)
            tlog.success()
            return DeleteTableRowResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(DeleteTableRowResult, tlog, exc)

    @mcp.tool(
        name="insert_table_column",
        description=(
            "Inserts an empty column to the left or right of the column of a reference cell (of the whole merged "
            "cell if it is merged) in the table starting at table_start_index, and returns the batch update "
            "reply. NOTE: this changes the table's structure and shifts later indexes. " + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def insert_table_column(
        document_id: str = Field(description=DOC_ID_DESC),
        table_start_index: int = Field(description=TABLE_START_DESC),
        column_index: int = Field(description=f"Column of the reference cell. {COLUMN_INDEX_DESC}"),
        row_index: int = Field(default=0, description=f"Row of the reference cell. {ROW_INDEX_DESC} Defaults to 0."),
        tab_id: str | None = Field(default=None, description=TABLE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=TABLE_SEGMENT_DESC),
        insert_right: bool = Field(
            default=False, description="True inserts to the right of the reference cell's column; false inserts to the left. Defaults to false.",
        ),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> InsertTableColumnResult:
        tlog = ToolLogger(logger, "insert_table_column")

        request = {"insertTableColumn": {
            "tableCellLocation": table_cell_location(table_start_index, row_index, column_index, tab_id, segment_id),
            "insertRight": insert_right,
        }}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = InsertTableColumnData(**resp)
            tlog.success()
            return InsertTableColumnResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(InsertTableColumnResult, tlog, exc)

    @mcp.tool(
        name="delete_table_column",
        description=(
            "DESTRUCTIVE — REQUIRES EXPLICIT USER CONFIRMATION BEFORE CALLING. "
            "Permanently deletes the column a reference cell spans, with all its content, from the table starting "
            "at table_start_index, and returns the batch update reply. If the cell is merged across several "
            "columns, all of those columns are deleted; if no columns remain, the whole table is deleted. The "
            "deleted content is not returned and cannot be restored through this server, only by hand from the "
            "document's version history. "
            + DESTRUCTIVE_CONFIRM.format(what="which table column and its content will be deleted")
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True),
    )
    def delete_table_column(
        document_id: str = Field(description=DOC_ID_DESC),
        table_start_index: int = Field(description=TABLE_START_DESC),
        column_index: int = Field(
            description=f"Column of the reference cell; the column it spans is deleted. {COLUMN_INDEX_DESC}",
        ),
        row_index: int = Field(default=0, description=f"Row of the reference cell. {ROW_INDEX_DESC} Defaults to 0."),
        tab_id: str | None = Field(default=None, description=TABLE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=TABLE_SEGMENT_DESC),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> DeleteTableColumnResult:
        tlog = ToolLogger(logger, "delete_table_column")

        request = {"deleteTableColumn": {
            "tableCellLocation": table_cell_location(table_start_index, row_index, column_index, tab_id, segment_id),
        }}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = DeleteTableColumnData(**resp)
            tlog.success()
            return DeleteTableColumnResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(DeleteTableColumnResult, tlog, exc)

    @mcp.tool(
        name="merge_table_cells",
        description=(
            "Merges a range of cells (starting cell plus row and column span) in the table starting at "
            "table_start_index into one cell, and returns the batch update reply. Text from the merged cells is "
            "concatenated into the head cell (upper-left for left-to-right content, upper-right otherwise). A "
            "non-rectangular range, which can happen with already-merged cells or non-rectangular tables, fails "
            "with 400. NOTE: this overwrites the cell layout of that range. " + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def merge_table_cells(
        document_id: str = Field(description=DOC_ID_DESC),
        table_start_index: int = Field(description=TABLE_START_DESC),
        row_index: int = Field(description=f"Row of the range's starting cell. {ROW_INDEX_DESC}"),
        column_index: int = Field(description=f"Column of the range's starting cell. {COLUMN_INDEX_DESC}"),
        row_span: int = Field(description="Number of rows the range covers."),
        column_span: int = Field(description="Number of columns the range covers."),
        tab_id: str | None = Field(default=None, description=TABLE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=TABLE_SEGMENT_DESC),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> MergeTableCellsResult:
        tlog = ToolLogger(logger, "merge_table_cells")

        if row_span < 1 or column_span < 1:
            return _err(MergeTableCellsResult, tlog, "VALIDATION_ERROR",
                        "`row_span` and `column_span` must be at least 1", 400)

        request = {"mergeTableCells": {"tableRange": {
            "tableCellLocation": table_cell_location(table_start_index, row_index, column_index, tab_id, segment_id),
            "rowSpan": row_span,
            "columnSpan": column_span,
        }}}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = MergeTableCellsData(**resp)
            tlog.success()
            return MergeTableCellsResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(MergeTableCellsResult, tlog, exc)

    @mcp.tool(
        name="update_table_cell_style",
        description=(
            "Updates the style (background color, content alignment, padding, border color, width and dash style) "
            "of a range of table cells, or of every cell when row_span and column_span are both omitted, and "
            "returns the batch update reply. Only the style params you set are changed; padding and border "
            "settings apply to all four sides. A border is always replaced whole, so border_color and "
            "border_width_pt must be set together (border_dash_style defaults to SOLID). A border shared with an "
            "adjacent cell is updated on that cell too. "
            "NOTE: this overwrites the set style properties on those cells. " + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def update_table_cell_style(
        document_id: str = Field(description=DOC_ID_DESC),
        table_start_index: int = Field(description=TABLE_START_DESC),
        row_index: int = Field(
            default=0, description=f"Row of the range's starting cell. {ROW_INDEX_DESC} Defaults to 0. Ignored when both spans are omitted.",
        ),
        column_index: int = Field(
            default=0, description=f"Column of the range's starting cell. {COLUMN_INDEX_DESC} Defaults to 0. Ignored when both spans are omitted.",
        ),
        row_span: int | None = Field(
            default=None,
            description="Number of rows the range covers. Set together with column_span; omit both to style the whole table.",
        ),
        column_span: int | None = Field(
            default=None,
            description="Number of columns the range covers. Set together with row_span; omit both to style the whole table.",
        ),
        tab_id: str | None = Field(default=None, description=TABLE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=TABLE_SEGMENT_DESC),
        background_color: str | None = Field(
            default=None, description=f"Cell background color. {HEX_COLOR_HINT} Omit to leave unchanged.",
        ),
        content_alignment: Literal["TOP", "MIDDLE", "BOTTOM"] | None = Field(
            default=None, description="Vertical alignment of the cell content. Omit to leave unchanged.",
        ),
        padding_pt: float | None = Field(
            default=None, description="Cell padding in points, applied to all four sides. Omit to leave unchanged.",
        ),
        border_color: str | None = Field(
            default=None,
            description=f"Border color, applied to all four borders; cannot be transparent. {HEX_COLOR_HINT} "
            "Set together with border_width_pt; omit both to leave the borders unchanged.",
        ),
        border_width_pt: float | None = Field(
            default=None,
            description="Border width in points, applied to all four borders; 0 hides the border. Set together "
            "with border_color; omit both to leave the borders unchanged.",
        ),
        border_dash_style: Literal["SOLID", "DOT", "DASH"] | None = Field(
            default=None,
            description="Border dash style, applied to all four borders. Used only with border_color and "
            "border_width_pt; defaults to SOLID when they are set.",
        ),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> UpdateTableCellStyleResult:
        tlog = ToolLogger(logger, "update_table_cell_style")

        if (row_span is None) != (column_span is None):
            return _err(UpdateTableCellStyleResult, tlog, "VALIDATION_ERROR",
                        "Set both `row_span` and `column_span`, or neither to style the whole table", 400)
        if (border_color is None) != (border_width_pt is None) or (
            border_dash_style is not None and border_color is None
        ):
            return _err(UpdateTableCellStyleResult, tlog, "VALIDATION_ERROR",
                        "A border is replaced whole: set `border_color` and `border_width_pt` together "
                        "(`border_dash_style` is optional and defaults to SOLID)", 400)
        if border_width_pt is not None and border_width_pt < 0:
            return _err(UpdateTableCellStyleResult, tlog, "VALIDATION_ERROR",
                        "`border_width_pt` must be 0 or greater", 400)
        if msg := hex_color_error(background_color=background_color, border_color=border_color):
            return _err(UpdateTableCellStyleResult, tlog, "VALIDATION_ERROR", msg, 400)

        style: dict[str, Any] = _compact({
            "backgroundColor": hex_color(background_color) if background_color else None,
            "contentAlignment": content_alignment,
        })
        fields = list(style)
        if padding_pt is not None:
            for side in ("paddingTop", "paddingBottom", "paddingLeft", "paddingRight"):
                style[side] = dimension(padding_pt)
                fields.append(side)
        if border_color is not None:
            # Google rejects sub-field masks (borderTop.color); each border must be sent whole.
            border = {
                "color": hex_color(border_color),
                "width": dimension(border_width_pt),
                "dashStyle": border_dash_style or "SOLID",
            }
            for side in _BORDER_SIDES:
                style[side] = border
                fields.append(side)
        if not fields:
            return _err(UpdateTableCellStyleResult, tlog, "VALIDATION_ERROR",
                        "Set at least one style param", 400)

        body: dict[str, Any] = {"tableCellStyle": style, "fields": ",".join(fields)}
        if row_span is None:
            body["tableStartLocation"] = location(table_start_index, tab_id, segment_id)
        else:
            body["tableRange"] = {
                "tableCellLocation": table_cell_location(
                    table_start_index, row_index, column_index, tab_id, segment_id,
                ),
                "rowSpan": row_span,
                "columnSpan": column_span,
            }
        try:
            resp = service.batch_update(
                document_id, [{"updateTableCellStyle": body}], write_control(write_mode, required_revision_id),
            )
            data = UpdateTableCellStyleData(**resp)
            tlog.success()
            return UpdateTableCellStyleResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(UpdateTableCellStyleResult, tlog, exc)
