"""Tool implementations for Self Code AI assistant."""

import os
import re
import subprocess
import fnmatch
from pathlib import Path
from datetime import datetime


def read_file(path: str, start_line: int = None, end_line: int = None) -> dict:
    """Read the contents of a file with optional line range."""
    try:
        path = os.path.abspath(path)
        if not os.path.exists(path):
            return {"error": f"File not found: {path}"}
        if not os.path.isfile(path):
            return {"error": f"Not a file: {path}"}

        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()

        total = len(lines)
        s = max(1, start_line) if start_line else 1
        e = min(total, end_line) if end_line else total

        numbered = ""
        for i, line in enumerate(lines[s - 1 : e], start=s):
            numbered += f"{i:4d} | {line}"

        return {"content": numbered, "path": path, "total_lines": total, "showing": f"{s}-{e}"}
    except Exception as ex:
        return {"error": str(ex)}


def write_file(path: str, content: str) -> dict:
    """Write content to a file, creating parent directories if needed."""
    try:
        path = os.path.abspath(path)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)

        lc = content.count("\n") + (1 if content and not content.endswith("\n") else 0)
        return {"success": True, "path": path, "lines_written": lc, "size_bytes": os.path.getsize(path)}
    except Exception as ex:
        return {"error": str(ex)}


def edit_file(path: str, old_content: str, new_content: str) -> dict:
    """Edit a file by replacing old_content with new_content."""
    try:
        path = os.path.abspath(path)
        if not os.path.exists(path):
            return {"error": f"File not found: {path}"}

        with open(path, "r", encoding="utf-8") as f:
            data = f.read()

        count = data.count(old_content)
        if count == 0:
            return {"error": "Target content not found in file. Ensure it matches exactly (including whitespace)."}
        if count > 1:
            return {"error": f"Found {count} matches. Be more specific to match exactly once."}

        data = data.replace(old_content, new_content, 1)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(data)

        return {"success": True, "path": path, "replacements": 1}
    except Exception as ex:
        return {"error": str(ex)}


def run_command(command: str, working_directory: str = None, timeout: int = 30) -> dict:
    """Run a terminal command and return output."""
    try:
        cwd = os.path.abspath(working_directory) if working_directory else os.getcwd()

        result = subprocess.run(
            command,
            shell=True,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )

        output = ""
        if result.stdout:
            output += result.stdout
        if result.stderr:
            output += ("\n--- STDERR ---\n" + result.stderr) if output else result.stderr

        # Truncate very long output
        if len(output) > 10000:
            output = output[:5000] + "\n\n... [truncated] ...\n\n" + output[-3000:]

        return {
            "exit_code": result.returncode,
            "output": output or "(no output)",
            "command": command,
            "cwd": cwd,
        }
    except subprocess.TimeoutExpired:
        return {"error": f"Command timed out after {timeout}s", "command": command}
    except Exception as ex:
        return {"error": str(ex), "command": command}


def search_files(query: str, search_path: str = ".", file_pattern: str = None, case_insensitive: bool = False) -> dict:
    """Search for text pattern in files (like grep)."""
    try:
        search_path = os.path.abspath(search_path)
        if not os.path.exists(search_path):
            return {"error": f"Path not found: {search_path}"}

        flags = re.IGNORECASE if case_insensitive else 0
        pattern = re.compile(re.escape(query), flags)

        matches = []
        max_matches = 50
        files_searched = 0

        skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv", ".selfcode"}
        binary_exts = {".exe", ".dll", ".bin", ".pyc", ".pyo", ".so", ".o", ".a", ".zip", ".tar", ".gz", ".jpg", ".png", ".gif", ".mp4", ".mp3", ".pdf"}

        for root, dirs, files in os.walk(search_path):
            dirs[:] = [d for d in dirs if d not in skip_dirs]

            for fname in files:
                if len(matches) >= max_matches:
                    break
                if file_pattern and not fnmatch.fnmatch(fname, file_pattern):
                    continue
                if Path(fname).suffix.lower() in binary_exts:
                    continue

                fpath = os.path.join(root, fname)
                files_searched += 1

                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                        for line_num, line in enumerate(f, 1):
                            if pattern.search(line):
                                matches.append({
                                    "file": os.path.relpath(fpath, search_path),
                                    "line": line_num,
                                    "content": line.rstrip()[:200],
                                })
                                if len(matches) >= max_matches:
                                    break
                except (PermissionError, OSError):
                    continue

        return {"matches": matches, "total_matches": len(matches), "files_searched": files_searched, "capped": len(matches) >= max_matches}
    except Exception as ex:
        return {"error": str(ex)}


def list_directory(path: str = ".", max_depth: int = 3) -> dict:
    """List directory contents in a tree structure."""
    try:
        path = os.path.abspath(path)
        if not os.path.exists(path):
            return {"error": f"Path not found: {path}"}
        if not os.path.isdir(path):
            return {"error": f"Not a directory: {path}"}

        skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv"}
        entries = []

        def _walk(dir_path, depth):
            if depth > max_depth:
                return
            try:
                items = sorted(os.listdir(dir_path))
            except PermissionError:
                return

            for item in items:
                if item in skip_dirs:
                    continue
                full = os.path.join(dir_path, item)
                rel = os.path.relpath(full, path)
                is_dir = os.path.isdir(full)
                entry = {"name": rel, "type": "directory" if is_dir else "file"}
                if not is_dir:
                    try:
                        entry["size"] = os.path.getsize(full)
                    except OSError:
                        entry["size"] = 0
                entries.append(entry)
                if is_dir and depth < max_depth:
                    _walk(full, depth + 1)

        _walk(path, 0)

        # Build tree text
        tree_text = f"📂 {path}\n"
        for e in entries[:200]:
            indent = "  " * e["name"].count(os.sep)
            icon = "📁" if e["type"] == "directory" else "📄"
            size_str = f" ({_fmt_size(e['size'])})" if "size" in e else ""
            tree_text += f"{indent}{icon} {os.path.basename(e['name'])}{size_str}\n"

        return {"tree": tree_text, "total_items": len(entries), "path": path}
    except Exception as ex:
        return {"error": str(ex)}


def get_file_info(path: str) -> dict:
    """Get metadata about a file."""
    try:
        path = os.path.abspath(path)
        if not os.path.exists(path):
            return {"error": f"Not found: {path}"}

        stat = os.stat(path)
        return {
            "path": path,
            "exists": True,
            "is_file": os.path.isfile(path),
            "is_directory": os.path.isdir(path),
            "size_bytes": stat.st_size,
            "size_human": _fmt_size(stat.st_size),
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "extension": Path(path).suffix,
        }
    except Exception as ex:
        return {"error": str(ex)}


def _fmt_size(b: int) -> str:
    for u in ["B", "KB", "MB", "GB"]:
        if b < 1024:
            return f"{b:.1f}{u}"
        b /= 1024
    return f"{b:.1f}TB"


# ── Tool dispatcher ──────────────────────────────────────────────
TOOL_MAP = {
    "read_file": read_file,
    "write_file": write_file,
    "edit_file": edit_file,
    "run_command": run_command,
    "search_files": search_files,
    "list_directory": list_directory,
    "get_file_info": get_file_info,
}


def execute_tool(name: str, args: dict) -> dict:
    """Execute a tool by name with given arguments."""
    if name not in TOOL_MAP:
        return {"error": f"Unknown tool: {name}"}
    try:
        # Convert args values - Gemini sometimes sends float for int params
        clean_args = {}
        for k, v in args.items():
            if isinstance(v, float) and v == int(v):
                clean_args[k] = int(v)
            else:
                clean_args[k] = v
        return TOOL_MAP[name](**clean_args)
    except TypeError as e:
        return {"error": f"Invalid arguments for {name}: {e}"}
    except Exception as e:
        return {"error": f"Tool execution failed: {e}"}
