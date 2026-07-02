"""
File System Tools for Agentic Workflow
Provides read/write capabilities for the LLM to inspect and modify code.
"""
import os
from langchain_core.tools import tool

@tool
def list_directory(path: str = ".") -> str:
    """List all files and directories in the specified path."""
    try:
        files = os.listdir(path)
        return f"Directory '{path}' contents:\n" + "\n".join([f"- {f}" for f in files])
    except Exception as e:
        return f"Error listing directory: {str(e)}"

@tool
def read_file(file_path: str) -> str:
    """Read the exact raw content of a file. Use this exact text for search_block."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        return f"--- File: {file_path} ---\n{content}"
    except Exception as e:
        return f"Error reading file: {str(e)}"

@tool
def replace_code_block(file_path: str, search_block: str, replace_block: str) -> str:
    """Perform an exact substring search and replace."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        if search_block not in content:
            return f"Error: search_block not found in {file_path}. Match exact whitespace and string."
        
        new_content = content.replace(search_block, replace_block)
        
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(new_content)
            
        return f"Success: Replaced code block in {file_path}. File written to disk."
    except Exception as e:
        return f"Error replacing code block: {str(e)}"