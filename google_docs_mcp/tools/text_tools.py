"""Text group: insert_text, delete_content_range, replace_all_text, update_text_style,
update_paragraph_style, create_paragraph_bullets, insert_page_break, delete_paragraph_bullets."""

import logging
from typing import Literal

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .. import service
from ..logging_utils import ToolLogger
from ..schemas.text import (
    CreateParagraphBulletsData,
    CreateParagraphBulletsResult,
    DeleteContentRangeData,
    DeleteContentRangeResult,
    DeleteParagraphBulletsData,
    DeleteParagraphBulletsResult,
    InsertPageBreakData,
    InsertPageBreakResult,
    InsertTextData,
    InsertTextResult,
    ReplaceAllTextData,
    ReplaceAllTextResult,
    UpdateParagraphStyleData,
    UpdateParagraphStyleResult,
    UpdateTextStyleData,
    UpdateTextStyleResult,
)
from ._helpers import (
    DESTRUCTIVE_CONFIRM,
    DOC_ID_DESC,
    END_INDEX_DESC,
    HEX_COLOR_HINT,
    INDEX_DESC,
    LOCATION_SEGMENT_DESC,
    LOCATION_TAB_DESC,
    RANGE_SEGMENT_DESC,
    RANGE_TAB_DESC,
    REQUIRED_REVISION_DESC,
    START_INDEX_DESC,
    UPDATE_NOTE,
    WRITE_MODE_DESC,
    _err,
    _handle_request_exc,
    dimension,
    doc_range,
    first_reply,
    hex_color,
    hex_color_error,
    insert_location,
    location_choice_error,
    range_error,
    style_with_fields,
    write_control,
)

logger = logging.getLogger("google-docs-mcp.tools.text")

WriteMode = Literal["EDIT", "SUGGEST"]
BulletPreset = Literal[
    "BULLET_DISC_CIRCLE_SQUARE", "BULLET_DIAMONDX_ARROW3D_SQUARE", "BULLET_CHECKBOX",
    "BULLET_ARROW_DIAMOND_DISC", "BULLET_STAR_CIRCLE_SQUARE", "BULLET_ARROW3D_CIRCLE_SQUARE",
    "BULLET_LEFTTRIANGLE_DIAMOND_DISC", "BULLET_DIAMONDX_HOLLOWDIAMOND_SQUARE",
    "BULLET_DIAMOND_CIRCLE_SQUARE", "NUMBERED_DECIMAL_ALPHA_ROMAN",
    "NUMBERED_DECIMAL_ALPHA_ROMAN_PARENS", "NUMBERED_DECIMAL_NESTED",
    "NUMBERED_UPPERALPHA_ALPHA_ROMAN", "NUMBERED_UPPERROMAN_UPPERALPHA_DECIMAL",
    "NUMBERED_ZERODECIMAL_ALPHA_ROMAN",
]


def register_text_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="insert_text",
        description=(
            "Inserts text at a UTF-16 index, or at the end of the body, a header, footer or footnote with "
            "at_end, and returns the batch update reply (documentId, writeControl, replies, suggestionResponses). "
            "Text must go inside an existing paragraph, so it cannot be inserted at a table's start index. A "
            "newline starts a new paragraph that copies the current paragraph's style, including bullets; "
            "control characters U+0000-U+0008 and U+000C-U+001F and private-use characters U+E000-U+F8FF are "
            "stripped. Inserting shifts the indexes of everything after it, so for several edits work from the "
            "highest index down. NOTE: this changes the document's content at that position. " + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def insert_text(
        document_id: str = Field(description=DOC_ID_DESC),
        text: str = Field(description="The text to insert. A newline character creates a new paragraph."),
        index: int | None = Field(default=None, description=INDEX_DESC),
        at_end: bool = Field(
            default=False,
            description="Insert at the end of the segment (immediately before its last newline) instead of at "
            "`index`. Set exactly one of `index` / `at_end`.",
        ),
        tab_id: str | None = Field(default=None, description=LOCATION_TAB_DESC),
        segment_id: str | None = Field(default=None, description=LOCATION_SEGMENT_DESC),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> InsertTextResult:
        tlog = ToolLogger(logger, "insert_text")

        if msg := location_choice_error(index, at_end):
            return _err(InsertTextResult, tlog, "VALIDATION_ERROR", msg, 400)

        request = {"insertText": {"text": text, **insert_location(index, at_end, tab_id, segment_id)}}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = InsertTextData(**resp)
            tlog.success()
            return InsertTextResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(InsertTextResult, tlog, exc)

    @mcp.tool(
        name="delete_content_range",
        description=(
            "DESTRUCTIVE — REQUIRES EXPLICIT USER CONFIRMATION BEFORE CALLING. "
            "Permanently deletes the content between start_index and end_index (UTF-16, end exclusive) in a "
            "tab's body, header, footer or footnote, and returns the batch update reply. Deleting across a "
            "paragraph boundary merges the two paragraphs, which can change paragraph styles, lists, positioned "
            "objects and bookmarks. Not allowed: one code unit of a surrogate pair; the last newline of a body, "
            "header, footer, footnote, table cell or table of contents; the start or end of a table, table of "
            "contents or equation without the whole element; the newline before a table, table of contents or "
            "section break without the element; or individual table rows or cells (use delete_table_row / "
            "delete_table_column). Content inside a table cell can be deleted. The deleted content is not returned "
            "and cannot be restored through this server, only by hand from the document's version history. "
            + DESTRUCTIVE_CONFIRM.format(what="which text and content in which range will be deleted")
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True),
    )
    def delete_content_range(
        document_id: str = Field(description=DOC_ID_DESC),
        start_index: int = Field(description=START_INDEX_DESC),
        end_index: int = Field(description=END_INDEX_DESC),
        tab_id: str | None = Field(default=None, description=RANGE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=RANGE_SEGMENT_DESC),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> DeleteContentRangeResult:
        tlog = ToolLogger(logger, "delete_content_range")

        if msg := range_error(start_index, end_index):
            return _err(DeleteContentRangeResult, tlog, "VALIDATION_ERROR", msg, 400)

        request = {"deleteContentRange": {"range": doc_range(start_index, end_index, tab_id, segment_id)}}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = DeleteContentRangeData(**resp)
            tlog.success()
            return DeleteContentRangeResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(DeleteContentRangeResult, tlog, exc)

    @mcp.tool(
        name="replace_all_text",
        description=(
            "DESTRUCTIVE — REQUIRES EXPLICIT USER CONFIRMATION BEFORE CALLING. "
            "Replaces every match of find_text (substring by default, optionally case-sensitive or a regular "
            "expression) with replace_text across all tabs, or only the given tab_ids, and returns "
            "occurrencesChanged with the batch update reply. Matches by text, so it needs no prior read of the "
            "document. Every match is overwritten in one call; the replaced text is not returned and cannot be "
            "restored through this server, only by hand from the document's version history. "
            + DESTRUCTIVE_CONFIRM.format(
                what="what text will be replaced, with what, in which tabs, and how matching works "
                "(case and regex)",
            )
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True),
    )
    def replace_all_text(
        document_id: str = Field(description=DOC_ID_DESC),
        find_text: str = Field(description="The text (or regular expression, with search_by_regex) to search for."),
        replace_text: str = Field(description="The text that replaces each match."),
        match_case: bool = Field(default=False, description="True for a case-sensitive search. Defaults to false."),
        search_by_regex: bool = Field(
            default=False,
            description="True to treat find_text as a regular expression; escape backslashes in the pattern. "
            "Defaults to false (plain substring match).",
        ),
        tab_ids: list[str] | None = Field(
            default=None,
            description="Tab IDs to replace in. Omit to replace in all tabs; in a single-tab document a "
            "provided ID must match that tab.",
        ),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> ReplaceAllTextResult:
        tlog = ToolLogger(logger, "replace_all_text")

        body: dict = {
            "containsText": {"text": find_text, "matchCase": match_case, "searchByRegex": search_by_regex},
            "replaceText": replace_text,
        }
        if tab_ids:
            body["tabsCriteria"] = {"tabIds": tab_ids}
        try:
            resp = service.batch_update(
                document_id, [{"replaceAllText": body}], write_control(write_mode, required_revision_id),
            )
            data = ReplaceAllTextData(
                **resp, occurrencesChanged=first_reply(resp, "replaceAllText").get("occurrencesChanged", 0),
            )
            tlog.success()
            return ReplaceAllTextResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(ReplaceAllTextResult, tlog, exc)

    @mcp.tool(
        name="update_text_style",
        description=(
            "Updates the character style (bold, italic, underline, strikethrough, small caps, font size, font "
            "family and weight, text and background color, link, superscript/subscript) of a UTF-16 index range "
            "and returns the batch update reply. Only the style params you set are changed; others keep their "
            "current value. If the range fully contains a list paragraph, its bullet gets the same style. "
            "Clearing a style back to its default is not supported here; use batch_update_document. NOTE: this "
            "overwrites the set style properties on the range. " + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def update_text_style(
        document_id: str = Field(description=DOC_ID_DESC),
        start_index: int = Field(description=START_INDEX_DESC),
        end_index: int = Field(description=END_INDEX_DESC),
        tab_id: str | None = Field(default=None, description=RANGE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=RANGE_SEGMENT_DESC),
        bold: bool | None = Field(default=None, description="Whether the text is bold. Omit to leave unchanged."),
        italic: bool | None = Field(default=None, description="Whether the text is italic. Omit to leave unchanged."),
        underline: bool | None = Field(default=None, description="Whether the text is underlined. Omit to leave unchanged."),
        strikethrough: bool | None = Field(
            default=None, description="Whether the text is struck through. Omit to leave unchanged.",
        ),
        small_caps: bool | None = Field(
            default=None, description="Whether the text is in small capital letters. Omit to leave unchanged.",
        ),
        font_size_pt: float | None = Field(default=None, description="Font size in points. Omit to leave unchanged."),
        font_family: str | None = Field(
            default=None,
            description="Font family from the Docs Font menu or Google Fonts; an unrecognized name renders as "
            "Arial. Omit to leave unchanged.",
        ),
        font_weight: int | None = Field(
            default=None,
            description="Font weight, a multiple of 100 from 100 to 900 (400 is normal). Needs font_family. "
            "Bold text with weight below 400 renders at 400, and at 400-699 renders at 700. Google stores "
            "weight 700 as `bold: true` with weight 400, so get_document reads it back that way. Omit to leave "
            "unchanged.",
        ),
        foreground_color: str | None = Field(
            default=None, description=f"Text color. {HEX_COLOR_HINT} Omit to leave unchanged.",
        ),
        background_color: str | None = Field(
            default=None, description=f"Text highlight (background) color. {HEX_COLOR_HINT} Omit to leave unchanged.",
        ),
        link_url: str | None = Field(default=None, description="External URL to link the text to. Omit to leave unchanged."),
        baseline_offset: Literal["NONE", "SUPERSCRIPT", "SUBSCRIPT"] | None = Field(
            default=None,
            description="Vertical offset. SUPERSCRIPT and SUBSCRIPT render in a smaller font automatically "
            "without changing font size. Omit to leave unchanged.",
        ),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> UpdateTextStyleResult:
        tlog = ToolLogger(logger, "update_text_style")

        if msg := range_error(start_index, end_index):
            return _err(UpdateTextStyleResult, tlog, "VALIDATION_ERROR", msg, 400)
        if font_weight is not None and font_family is None:
            return _err(UpdateTextStyleResult, tlog, "VALIDATION_ERROR",
                        "`font_weight` needs `font_family`", 400)
        if font_weight is not None and (font_weight % 100 or not 100 <= font_weight <= 900):
            return _err(UpdateTextStyleResult, tlog, "VALIDATION_ERROR",
                        "`font_weight` must be a multiple of 100 between 100 and 900", 400)
        if msg := hex_color_error(foreground_color=foreground_color, background_color=background_color):
            return _err(UpdateTextStyleResult, tlog, "VALIDATION_ERROR", msg, 400)

        weighted = None
        if font_family is not None:
            weighted = {"fontFamily": font_family}
            if font_weight is not None:
                weighted["weight"] = font_weight
        style, fields = style_with_fields({
            "bold": bold,
            "italic": italic,
            "underline": underline,
            "strikethrough": strikethrough,
            "smallCaps": small_caps,
            "fontSize": dimension(font_size_pt) if font_size_pt is not None else None,
            "weightedFontFamily": weighted,
            "foregroundColor": hex_color(foreground_color) if foreground_color else None,
            "backgroundColor": hex_color(background_color) if background_color else None,
            "link": {"url": link_url} if link_url is not None else None,
            "baselineOffset": baseline_offset,
        })
        if not fields:
            return _err(UpdateTextStyleResult, tlog, "VALIDATION_ERROR",
                        "Set at least one style param", 400)

        request = {"updateTextStyle": {
            "range": doc_range(start_index, end_index, tab_id, segment_id),
            "textStyle": style,
            "fields": fields,
        }}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = UpdateTextStyleData(**resp)
            tlog.success()
            return UpdateTextStyleResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(UpdateTextStyleResult, tlog, exc)

    @mcp.tool(
        name="update_paragraph_style",
        description=(
            "Updates the paragraph style (named style such as HEADING_1, alignment, line spacing, space "
            "above/below, indents, direction, keep-with-next, keep-lines-together, page break before, shading) "
            "of every paragraph the UTF-16 index range overlaps, and returns the batch update reply. Only the "
            "style params you set are changed; the named style is applied before the other properties. The range "
            "may extend to adjacent newlines. Borders and other paragraph style fields are reachable through "
            "batch_update_document. NOTE: this overwrites the set style properties on those paragraphs. "
            + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def update_paragraph_style(
        document_id: str = Field(description=DOC_ID_DESC),
        start_index: int = Field(description=START_INDEX_DESC),
        end_index: int = Field(description=END_INDEX_DESC),
        tab_id: str | None = Field(default=None, description=RANGE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=RANGE_SEGMENT_DESC),
        named_style_type: Literal[
            "NORMAL_TEXT", "TITLE", "SUBTITLE", "HEADING_1", "HEADING_2", "HEADING_3",
            "HEADING_4", "HEADING_5", "HEADING_6",
        ] | None = Field(
            default=None,
            description="Named style (title, subtitle, heading level or normal text); applied before the other "
            "properties because it affects them. Omit to leave unchanged.",
        ),
        alignment: Literal["START", "CENTER", "END", "JUSTIFIED"] | None = Field(
            default=None, description="Text alignment. Omit to leave unchanged.",
        ),
        line_spacing: float | None = Field(
            default=None, description="Line spacing as a percentage of normal, where normal is 100.0. Omit to leave unchanged.",
        ),
        space_above_pt: float | None = Field(
            default=None, description="Extra space above the paragraph, in points. Omit to leave unchanged.",
        ),
        space_below_pt: float | None = Field(
            default=None, description="Extra space below the paragraph, in points. Omit to leave unchanged.",
        ),
        indent_start_pt: float | None = Field(
            default=None,
            description="Indent on the side where text starts (per paragraph direction), in points. Omit to leave unchanged.",
        ),
        indent_end_pt: float | None = Field(
            default=None,
            description="Indent on the side where text ends (per paragraph direction), in points. Omit to leave unchanged.",
        ),
        indent_first_line_pt: float | None = Field(
            default=None, description="Indent of the first line, in points. Omit to leave unchanged.",
        ),
        direction: Literal["LEFT_TO_RIGHT", "RIGHT_TO_LEFT"] | None = Field(
            default=None, description="Text direction. Omit to leave unchanged.",
        ),
        keep_with_next: bool | None = Field(
            default=None,
            description="Keep at least part of the paragraph on the same page or column as the next one. "
            "Omit to leave unchanged.",
        ),
        keep_lines_together: bool | None = Field(
            default=None,
            description="Keep all lines of the paragraph on the same page or column. Omit to leave unchanged.",
        ),
        page_break_before: bool | None = Field(
            default=None,
            description="Start the paragraph at the top of a page. Setting it in a table, header, footer or "
            "footnote can fail with 400. Omit to leave unchanged.",
        ),
        shading_color: str | None = Field(
            default=None, description=f"Paragraph shading (background) color. {HEX_COLOR_HINT} Omit to leave unchanged.",
        ),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> UpdateParagraphStyleResult:
        tlog = ToolLogger(logger, "update_paragraph_style")

        if msg := range_error(start_index, end_index):
            return _err(UpdateParagraphStyleResult, tlog, "VALIDATION_ERROR", msg, 400)
        if msg := hex_color_error(shading_color=shading_color):
            return _err(UpdateParagraphStyleResult, tlog, "VALIDATION_ERROR", msg, 400)

        def _pt(v):
            return dimension(v) if v is not None else None

        style, fields = style_with_fields({
            "namedStyleType": named_style_type,
            "alignment": alignment,
            "lineSpacing": line_spacing,
            "spaceAbove": _pt(space_above_pt),
            "spaceBelow": _pt(space_below_pt),
            "indentStart": _pt(indent_start_pt),
            "indentEnd": _pt(indent_end_pt),
            "indentFirstLine": _pt(indent_first_line_pt),
            "direction": direction,
            "keepWithNext": keep_with_next,
            "keepLinesTogether": keep_lines_together,
            "pageBreakBefore": page_break_before,
            "shading": {"backgroundColor": hex_color(shading_color)} if shading_color else None,
        })
        if not fields:
            return _err(UpdateParagraphStyleResult, tlog, "VALIDATION_ERROR",
                        "Set at least one style param", 400)

        request = {"updateParagraphStyle": {
            "range": doc_range(start_index, end_index, tab_id, segment_id),
            "paragraphStyle": style,
            "fields": fields,
        }}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = UpdateParagraphStyleData(**resp)
            tlog.success()
            return UpdateParagraphStyleResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(UpdateParagraphStyleResult, tlog, exc)

    @mcp.tool(
        name="create_paragraph_bullets",
        description=(
            "Turns every paragraph the UTF-16 index range overlaps into a bulleted or numbered list item using a "
            "bullet preset, and returns the batch update reply. Each paragraph's nesting level comes from its "
            "leading tab characters, which are removed (shifting later indexes). Paragraphs are joined to a "
            "matching list immediately before them. NOTE: this overwrites the list formatting of those "
            "paragraphs. " + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def create_paragraph_bullets(
        document_id: str = Field(description=DOC_ID_DESC),
        start_index: int = Field(description=START_INDEX_DESC),
        end_index: int = Field(description=END_INDEX_DESC),
        bullet_preset: BulletPreset = Field(
            description="Bullet glyph preset. BULLET_* presets make bulleted lists (BULLET_CHECKBOX makes a "
            "checklist); NUMBERED_* presets make numbered lists.",
        ),
        tab_id: str | None = Field(default=None, description=RANGE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=RANGE_SEGMENT_DESC),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> CreateParagraphBulletsResult:
        tlog = ToolLogger(logger, "create_paragraph_bullets")

        if msg := range_error(start_index, end_index):
            return _err(CreateParagraphBulletsResult, tlog, "VALIDATION_ERROR", msg, 400)

        request = {"createParagraphBullets": {
            "range": doc_range(start_index, end_index, tab_id, segment_id),
            "bulletPreset": bullet_preset,
        }}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = CreateParagraphBulletsData(**resp)
            tlog.success()
            return CreateParagraphBulletsResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(CreateParagraphBulletsResult, tlog, exc)

    @mcp.tool(
        name="insert_page_break",
        description=(
            "Inserts a page break followed by a newline at a UTF-16 index, or at the end of the body with "
            "at_end, and returns the batch update reply. Page breaks go only in the document body, inside an "
            "existing paragraph: not at a table's start index, and not inside a table, equation, footnote, "
            "header or footer. NOTE: this changes the document's content at that position. " + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def insert_page_break(
        document_id: str = Field(description=DOC_ID_DESC),
        index: int | None = Field(default=None, description=INDEX_DESC),
        at_end: bool = Field(
            default=False,
            description="Insert at the end of the document body instead of at `index`. Set exactly one of "
            "`index` / `at_end`.",
        ),
        tab_id: str | None = Field(default=None, description=LOCATION_TAB_DESC),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> InsertPageBreakResult:
        tlog = ToolLogger(logger, "insert_page_break")

        if msg := location_choice_error(index, at_end):
            return _err(InsertPageBreakResult, tlog, "VALIDATION_ERROR", msg, 400)

        request = {"insertPageBreak": insert_location(index, at_end, tab_id)}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = InsertPageBreakData(**resp)
            tlog.success()
            return InsertPageBreakResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(InsertPageBreakResult, tlog, exc)

    @mcp.tool(
        name="delete_paragraph_bullets",
        description=(
            "Removes the bullets or numbering from every paragraph the UTF-16 index range overlaps, keeping each "
            "paragraph's nesting level as indentation, and returns the batch update reply. The text itself is "
            "kept. NOTE: this overwrites the list formatting of those paragraphs. " + UPDATE_NOTE
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def delete_paragraph_bullets(
        document_id: str = Field(description=DOC_ID_DESC),
        start_index: int = Field(description=START_INDEX_DESC),
        end_index: int = Field(description=END_INDEX_DESC),
        tab_id: str | None = Field(default=None, description=RANGE_TAB_DESC),
        segment_id: str | None = Field(default=None, description=RANGE_SEGMENT_DESC),
        write_mode: WriteMode = Field(default="EDIT", description=WRITE_MODE_DESC),
        required_revision_id: str | None = Field(default=None, description=REQUIRED_REVISION_DESC),
    ) -> DeleteParagraphBulletsResult:
        tlog = ToolLogger(logger, "delete_paragraph_bullets")

        if msg := range_error(start_index, end_index):
            return _err(DeleteParagraphBulletsResult, tlog, "VALIDATION_ERROR", msg, 400)

        request = {"deleteParagraphBullets": {"range": doc_range(start_index, end_index, tab_id, segment_id)}}
        try:
            resp = service.batch_update(
                document_id, [request], write_control(write_mode, required_revision_id),
            )
            data = DeleteParagraphBulletsData(**resp)
            tlog.success()
            return DeleteParagraphBulletsResult(success=True, statusCode=200, data=data)
        except Exception as exc:
            return _handle_request_exc(DeleteParagraphBulletsResult, tlog, exc)
