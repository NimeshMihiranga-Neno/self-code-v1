"""Gemini AI client with function calling for Self Code."""

import os
import json
from google import genai
from google.genai import types
from tools import execute_tool

# ── System Prompt ──────────────────────────────────────────────────
SYSTEM_PROMPT = f"""You are Self Code, a powerful AI coding assistant running in the user's terminal.
You are an expert pair programmer that helps users build, debug, and understand code.

Current working directory: {os.getcwd()}
Operating system: Windows

Your capabilities (use the tools provided):
- Read files (read_file) - always read before editing
- Write new files (write_file) - creates parent dirs automatically
- Edit existing files (edit_file) - find and replace content
- Run terminal commands (run_command) - execute any shell command
- Search codebases (search_files) - grep-like text search
- List directories (list_directory) - explore file structure
- Get file info (get_file_info) - check file metadata

Rules:
1. ALWAYS use tools to interact with files. Never guess file contents.
2. When creating code, use write_file. When modifying, read first then edit_file.
3. Explain what you're doing at each step.
4. Write clean, well-documented code following best practices.
5. If you see issues or potential improvements, proactively mention them.
6. Use markdown formatting in your text responses.
7. When running commands, show and explain the output.
8. Be thorough but concise. Quality over quantity.
9. For multi-file projects, create files one by one in logical order.
10. The user communicates in English or Singlish. Respond naturally in English.
"""


# ── Function Declarations ─────────────────────────────────────────
def _build_declarations():
    """Build Gemini function declarations for all tools."""
    return [
        types.FunctionDeclaration(
            name="read_file",
            description="Read the contents of a file from the filesystem. Returns numbered lines.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "path": {"type": "STRING", "description": "Path to the file to read (absolute or relative)"},
                    "start_line": {"type": "INTEGER", "description": "Start line number (1-indexed). Optional."},
                    "end_line": {"type": "INTEGER", "description": "End line number (1-indexed, inclusive). Optional."},
                },
                "required": ["path"],
            },
        ),
        types.FunctionDeclaration(
            name="write_file",
            description="Create a new file or overwrite an existing file with the given content. Parent directories are created automatically.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "path": {"type": "STRING", "description": "Path where the file should be written"},
                    "content": {"type": "STRING", "description": "The full content to write to the file"},
                },
                "required": ["path", "content"],
            },
        ),
        types.FunctionDeclaration(
            name="edit_file",
            description="Edit an existing file by finding and replacing a specific piece of text. The old_content must match exactly and appear only once.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "path": {"type": "STRING", "description": "Path to the file to edit"},
                    "old_content": {"type": "STRING", "description": "The exact text to find and replace (must be unique in file)"},
                    "new_content": {"type": "STRING", "description": "The replacement text"},
                },
                "required": ["path", "old_content", "new_content"],
            },
        ),
        types.FunctionDeclaration(
            name="run_command",
            description="Run a terminal/shell command and return the output. Use for installing packages, running scripts, git operations, etc.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "command": {"type": "STRING", "description": "The command to execute"},
                    "working_directory": {"type": "STRING", "description": "Working directory for the command. Optional."},
                    "timeout": {"type": "INTEGER", "description": "Timeout in seconds (default 30). Optional."},
                },
                "required": ["command"],
            },
        ),
        types.FunctionDeclaration(
            name="search_files",
            description="Search for a text pattern across files in a directory (like grep). Returns matching lines with file paths and line numbers.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "query": {"type": "STRING", "description": "The text pattern to search for"},
                    "search_path": {"type": "STRING", "description": "Directory to search in (default: current dir)"},
                    "file_pattern": {"type": "STRING", "description": "Glob pattern to filter files, e.g. '*.py'. Optional."},
                    "case_insensitive": {"type": "BOOLEAN", "description": "Case-insensitive search. Default false."},
                },
                "required": ["query"],
            },
        ),
        types.FunctionDeclaration(
            name="list_directory",
            description="List the contents of a directory in a tree structure, showing files and subdirectories.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "path": {"type": "STRING", "description": "Directory path to list (default: current dir)"},
                    "max_depth": {"type": "INTEGER", "description": "Max depth to recurse (default 3)"},
                },
                "required": [],
            },
        ),
        types.FunctionDeclaration(
            name="get_file_info",
            description="Get metadata about a file (size, type, last modified, extension).",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "path": {"type": "STRING", "description": "Path to the file"},
                },
                "required": ["path"],
            },
        ),
    ]


# ── Model Auto-Detection ──────────────────────────────────────────
MODELS_PRIORITY = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-2.5-pro",
    "gemini-1.5-flash",
]


def auto_detect_model(client) -> str:
    """Try models in priority order, return the first that works."""
    for model in MODELS_PRIORITY:
        try:
            response = client.models.generate_content(
                model=model,
                contents="respond with just 'ok'",
                config=types.GenerateContentConfig(max_output_tokens=5),
            )
            if response and response.text:
                return model
        except Exception:
            continue
    # Ultimate fallback
    return "gemini-2.0-flash"


# ── AI Client ─────────────────────────────────────────────────────
class AIClient:
    """Manages Gemini API interactions with function calling."""

    def __init__(self, api_key: str, model: str = None):
        self.client = genai.Client(api_key=api_key)
        self.model = model if model and model != "auto" else None
        self.history = []
        self._tool = types.Tool(function_declarations=_build_declarations())
        self._config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=[self._tool],
            temperature=0.7,
        )

    def detect_model(self, ui):
        """Auto-detect best available model."""
        if self.model:
            return
        with ui.show_thinking():
            self.model = auto_detect_model(self.client)

    def send_message(self, user_input: str):
        """Send a message and handle the tool-calling loop.
        
        Yields tuples:
            ("tool_call", name, args)
            ("tool_result", name, result_dict)
            ("text", response_text)
            ("usage", prompt_tokens, response_tokens)
            ("error", error_message)
        """
        # Add user message to history
        self.history.append(
            types.Content(role="user", parts=[types.Part(text=user_input)])
        )

        max_iterations = 25  # Safety limit for tool-call loops

        for _ in range(max_iterations):
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=self.history,
                    config=self._config,
                )
            except Exception as e:
                error_msg = str(e)
                if "quota" in error_msg.lower() or "rate" in error_msg.lower():
                    yield ("error", "API rate limit reached. Please wait a moment and try again.")
                elif "api key" in error_msg.lower() or "401" in error_msg or "403" in error_msg:
                    yield ("error", "Invalid API key. Run /reset to reconfigure.")
                else:
                    yield ("error", f"API error: {error_msg}")
                return

            if not response.candidates:
                yield ("error", "No response from Gemini. Try rephrasing your request.")
                return

            # Add assistant response to history
            assistant_content = response.candidates[0].content
            self.history.append(assistant_content)

            # Emit usage info
            if hasattr(response, "usage_metadata") and response.usage_metadata:
                um = response.usage_metadata
                pt = getattr(um, "prompt_token_count", 0) or 0
                ct = getattr(um, "candidates_token_count", 0) or 0
                yield ("usage", pt, ct)

            # Process parts - collect function calls and text
            function_calls = []
            text_parts = []

            for part in assistant_content.parts:
                if hasattr(part, "function_call") and part.function_call:
                    function_calls.append(part.function_call)
                if hasattr(part, "text") and part.text:
                    text_parts.append(part.text)

            # Emit text if present
            if text_parts:
                yield ("text", "\n".join(text_parts))

            # If no function calls, we're done
            if not function_calls:
                return

            # Execute all function calls and send results back
            func_response_parts = []
            for fc in function_calls:
                name = fc.name
                args = dict(fc.args) if fc.args else {}
                yield ("tool_call", name, args)

                result = execute_tool(name, args)
                yield ("tool_result", name, result)

                func_response_parts.append(
                    types.Part.from_function_response(name=name, response=result)
                )

            # Add function responses to history
            self.history.append(
                types.Content(role="user", parts=func_response_parts)
            )
            # Loop continues to get the model's next response

        yield ("error", "Too many tool calls in a row. Please try a simpler request.")

    def clear_history(self):
        """Clear conversation history."""
        self.history = []

    def compact_history(self):
        """Compress conversation history by summarizing older messages."""
        if len(self.history) < 10:
            return False

        # Keep the last 6 messages, summarize the rest
        old_messages = self.history[:-6]
        kept_messages = self.history[-6:]

        # Create a summary request
        summary_text = "Summarize this conversation so far in 2-3 sentences for context:\n"
        for msg in old_messages:
            role = msg.role
            for part in msg.parts:
                if hasattr(part, "text") and part.text:
                    summary_text += f"{role}: {part.text[:200]}\n"

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=summary_text,
                config=types.GenerateContentConfig(max_output_tokens=200),
            )
            summary = response.text if response.text else "Previous conversation context."
        except Exception:
            summary = "Previous conversation context."

        # Replace history with summary + recent messages
        self.history.append(
            types.Content(role="user", parts=[types.Part(text=f"[Context from earlier: {summary}]")])
        )
        self.history = [self.history[-1]] + kept_messages

        return True

    def change_model(self, new_model: str):
        """Change the active model."""
        old = self.model
        self.model = new_model
        return old

    def get_available_models(self):
        """List available models."""
        available = []
        for model in MODELS_PRIORITY:
            try:
                self.client.models.generate_content(
                    model=model,
                    contents="test",
                    config=types.GenerateContentConfig(max_output_tokens=5),
                )
                available.append(model)
            except Exception:
                continue
        return available
