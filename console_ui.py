"""Rich console UI for Self Code AI assistant."""

import os
import sys
import getpass
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.text import Text
from rich.table import Table
from rich.syntax import Syntax
from rich.rule import Rule
from rich import box

console = Console()

BANNER = r"""
[bold cyan]
  ███████╗███████╗██╗     ███████╗
  ██╔════╝██╔════╝██║     ██╔════╝
  ███████╗█████╗  ██║     █████╗
  ╚════██║██╔══╝  ██║     ██╔══╝
  ███████║███████╗███████╗██║
  ╚══════╝╚══════╝╚══════╝╚═╝
      [bold magenta]██████╗ ██████╗ ██████╗ ███████╗[/]
     [bold magenta]██╔════╝██╔═══██╗██╔══██╗██╔════╝[/]
     [bold magenta]██║     ██║   ██║██║  ██║█████╗[/]
     [bold magenta]██║     ██║   ██║██║  ██║██╔══╝[/]
     [bold magenta]╚██████╗╚██████╔╝██████╔╝███████╗[/]
      [bold magenta]╚═════╝ ╚═════╝ ╚═════╝ ╚══════╝[/]
[/]"""

TAGLINE = "[dim]AI Coding Assistant • Powered by Google Gemini[/dim]"


class SelfCodeUI:
    """Handles all terminal UI rendering."""

    def __init__(self):
        self.console = console

    # ── Banners & Headers ──────────────────────────────────────

    def show_banner(self):
        self.console.print(BANNER, justify="center")
        self.console.print(TAGLINE, justify="center")
        self.console.print()

    def show_setup_header(self):
        self.console.print()
        self.console.print(
            Panel(
                "[bold yellow]First Time Setup[/]\n[dim]Let's get you configured![/dim]",
                border_style="yellow",
                box=box.DOUBLE,
            )
        )
        self.console.print()

    def show_login_header(self, email: str):
        self.console.print()
        self.console.print(
            Panel(
                f"[bold cyan]Welcome Back![/]\n[dim]Logged in as: {email}[/dim]",
                border_style="cyan",
                box=box.ROUNDED,
            )
        )
        self.console.print()

    def show_welcome(self, model: str, email: str):
        table = Table(box=box.SIMPLE_HEAVY, border_style="cyan", show_header=False, padding=(0, 2))
        table.add_column(style="dim")
        table.add_column(style="bold")
        table.add_row("👤 User", email)
        table.add_row("🤖 Model", model)
        table.add_row("📂 Working Dir", os.getcwd())
        table.add_row("💡 Help", "Type /help for commands")
        self.console.print()
        self.console.print(table)
        self.console.print()
        self.console.print(Rule(style="dim cyan"))
        self.console.print()

    # ── Input ──────────────────────────────────────────────────

    def prompt_input(self, label: str) -> str:
        return self.console.input(f"  {label}: ")

    def prompt_password(self, label: str) -> str:
        self.console.print(f"  {label}: ", end="")
        return getpass.getpass("")

    def get_user_input(self) -> str:
        try:
            self.console.print()
            text = self.console.input("[bold green]You >[/] ")
            return text.strip()
        except (EOFError, KeyboardInterrupt):
            return "/exit"

    # ── Messages ───────────────────────────────────────────────

    def show_success(self, msg: str):
        self.console.print(f"\n  [bold green]✅ {msg}[/]\n")

    def show_error(self, msg: str):
        self.console.print(f"  [bold red]❌ {msg}[/]")

    def show_info(self, msg: str):
        self.console.print(f"  [dim cyan]ℹ️  {msg}[/]")

    def show_warning(self, msg: str):
        self.console.print(f"  [bold yellow]⚠️  {msg}[/]")

    # ── AI Response ────────────────────────────────────────────

    def show_ai_response(self, text: str):
        self.console.print()
        self.console.print(
            Panel(
                Markdown(text),
                title="[bold cyan]🤖 Self Code[/]",
                border_style="cyan",
                box=box.ROUNDED,
                padding=(1, 2),
            )
        )

    # ── Tool Calls ─────────────────────────────────────────────

    def show_tool_call(self, name: str, args: dict):
        icon_map = {
            "read_file": "📖",
            "write_file": "📝",
            "edit_file": "✏️",
            "run_command": "⚡",
            "search_files": "🔍",
            "list_directory": "📂",
            "get_file_info": "ℹ️",
        }
        icon = icon_map.get(name, "🔧")

        # Build a short summary of args
        summary_parts = []
        for k, v in args.items():
            val = str(v)
            if len(val) > 80:
                val = val[:77] + "..."
            summary_parts.append(f"[dim]{k}:[/] {val}")
        summary = " │ ".join(summary_parts)

        self.console.print(f"  {icon} [bold yellow]{name}[/] {summary}")

    def show_tool_result(self, name: str, result: dict):
        if "error" in result:
            self.console.print(f"     [bold red]✗ Error: {result['error']}[/]")
            return

        if name == "read_file":
            content = result.get("content", "")
            if len(content) > 500:
                content = content[:500] + "\n... (truncated)"
            self.console.print(f"     [green]✓[/] [dim]{result.get('showing', '')} of {result.get('total_lines', '?')} lines[/]")
        elif name == "write_file":
            self.console.print(f"     [green]✓ Created[/] {result.get('path', '')} [dim]({result.get('lines_written', 0)} lines)[/]")
        elif name == "edit_file":
            self.console.print(f"     [green]✓ Edited[/] {result.get('path', '')} [dim]({result.get('replacements', 0)} replacements)[/]")
        elif name == "run_command":
            code = result.get("exit_code", -1)
            status = "[green]✓[/]" if code == 0 else f"[red]✗ exit {code}[/]"
            output = result.get("output", "")
            self.console.print(f"     {status} [dim]{result.get('command', '')}[/]")
            if output and output != "(no output)":
                # Show truncated output
                lines = output.split("\n")
                show = lines[:15]
                if len(lines) > 15:
                    show.append(f"... ({len(lines) - 15} more lines)")
                for line in show:
                    self.console.print(f"     [dim]│[/] {line}")
        elif name == "search_files":
            total = result.get("total_matches", 0)
            self.console.print(f"     [green]✓[/] Found [bold]{total}[/] matches in {result.get('files_searched', 0)} files")
        elif name == "list_directory":
            tree = result.get("tree", "")
            lines = tree.split("\n")[:20]
            for line in lines:
                self.console.print(f"     {line}")
            if len(tree.split("\n")) > 20:
                self.console.print(f"     [dim]... ({result.get('total_items', 0)} total items)[/]")
        elif name == "get_file_info":
            self.console.print(f"     [green]✓[/] {result.get('path', '')} [dim]({result.get('size_human', '')})[/]")
        else:
            self.console.print(f"     [green]✓[/] [dim]Done[/]")

    # ── Spinner ────────────────────────────────────────────────

    def show_thinking(self):
        """Return a status context manager for thinking animation."""
        return self.console.status("[bold cyan]🤔 Thinking...[/]", spinner="dots")

    # ── Help ───────────────────────────────────────────────────

    def show_help(self):
        table = Table(title="⚡ Self Code Commands", box=box.ROUNDED, border_style="cyan")
        table.add_column("Command", style="bold yellow")
        table.add_column("Description", style="white")
        table.add_row("/help", "Show this help menu")
        table.add_row("/clear", "Clear conversation history")
        table.add_row("/model", "Show or switch AI model")
        table.add_row("/compact", "Compress conversation context")
        table.add_row("/config", "Show current configuration")
        table.add_row("/reset", "Reset all settings (re-setup)")
        table.add_row("/exit", "Exit Self Code")
        self.console.print()
        self.console.print(table)
        self.console.print()
        self.console.print("[dim]  Or just type your coding request![/dim]")

    def show_config(self, email: str, model: str):
        table = Table(box=box.ROUNDED, border_style="dim", show_header=False)
        table.add_column(style="bold")
        table.add_column()
        table.add_row("Email", email)
        table.add_row("Model", model)
        table.add_row("Config Dir", str(os.path.expanduser("~/.selfcode")))
        table.add_row("Working Dir", os.getcwd())
        self.console.print()
        self.console.print(table)

    def show_goodbye(self):
        self.console.print()
        self.console.print(
            Panel(
                "[bold cyan]👋 Goodbye! Happy Coding![/]",
                border_style="cyan",
                box=box.ROUNDED,
            )
        )
        self.console.print()

    def show_model_changed(self, old_model: str, new_model: str):
        self.console.print(f"  [green]✓[/] Model changed: [dim]{old_model}[/] → [bold cyan]{new_model}[/]")

    def show_token_usage(self, prompt_tokens: int, response_tokens: int):
        self.console.print(f"  [dim]Tokens: {prompt_tokens} in / {response_tokens} out[/]")
