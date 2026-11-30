"""MewCP Google Docs tool registration."""

from fastmcp import FastMCP

from .documents_tools import register_documents_tools
from .text_tools import register_text_tools
from .tables_tools import register_tables_tools
from .images_tools import register_images_tools
from .headers_footers_tools import register_headers_footers_tools
from .tabs_tools import register_tabs_tools
from .comments_tools import register_comments_tools
from .suggestions_tools import register_suggestions_tools


def register_tools(mcp: FastMCP) -> None:
    register_documents_tools(mcp)
    register_text_tools(mcp)
    register_tables_tools(mcp)
    register_images_tools(mcp)
    register_headers_footers_tools(mcp)
    register_tabs_tools(mcp)
    register_comments_tools(mcp)
    register_suggestions_tools(mcp)
