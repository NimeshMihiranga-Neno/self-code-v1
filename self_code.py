"""
Self Code - AI Coding Assistant powered by Google Gemini
A terminal-based AI pair programmer similar to Claude Code.
"""

import sys
import os

VERSION = "1.0.0"


def check_dependencies():
    """Check all required packages are installed."""
    missing = []
    try:
        from google import genai  # noqa: F401
    except ImportError:
        missing.append("google-genai")
    try:
        import rich  # noqa: F401
    except ImportError:
        missing.append("rich")
    try:
        import cryptography  # noqa: F401
    except ImportError:
        missing.append("cryptography")

    if missing:
        print("\n  ❌ Missing required packages:")
        for pkg in missing:
            print(f"     - {pkg}")
        print(f"\n  Run: pip install {' '.join(missing)}")
        print("  Or run: setup.bat\n")
        sys.exit(1)


def handle_command(command: str, ai_client, config, ui) -> bool:
    """Handle slash commands. Returns True if should continue REPL."""
    cmd = command.lower().strip()

    if cmd == "/help":
        ui.show_help()
        return True

    elif cmd == "/clear":
        ai_client.clear_history()
        ui.show_success("Conversation history cleared!")
        return True

    elif cmd == "/compact":
        result = ai_client.compact_history()
        if result:
            ui.show_success("Conversation compacted! Older messages summarized.")
        else:
            ui.show_info("Conversation is too short to compact.")
        return True

    elif cmd == "/config":
        ui.show_config(config.email, ai_client.model)
        return True

    elif cmd == "/model":
        ui.show_info(f"Current model: {ai_client.model}")
        ui.show_info("Detecting available models...")
        with ui.show_thinking():
            available = ai_client.get_available_models()
        if available:
            ui.console.print()
            for i, m in enumerate(available, 1):
                marker = " [bold cyan]← current[/]" if m == ai_client.model else ""
                ui.console.print(f"  {i}. [bold]{m}[/]{marker}")
            ui.console.print()
            choice = ui.prompt_input("Enter model number (or press Enter to cancel)")
            if choice.isdigit() and 1 <= int(choice) <= len(available):
                new_model = available[int(choice) - 1]
                old = ai_client.change_model(new_model)
                config.update_model(new_model)
                ui.show_model_changed(old, new_model)
            else:
                ui.show_info("Model unchanged.")
        else:
            ui.show_error("Could not detect available models.")
        return True

    elif cmd == "/reset":
        ui.show_warning("This will delete all settings and require re-setup.")
        confirm = ui.prompt_input("Type 'yes' to confirm")
        if confirm.lower() == "yes":
            config.reset()
            ui.show_success("Settings reset. Restart Self Code to re-setup.")
            return False
        else:
            ui.show_info("Reset cancelled.")
        return True

    elif cmd in ("/exit", "/quit", "/q"):
        return False

    else:
        ui.show_error(f"Unknown command: {command}. Type /help for available commands.")
        return True


def run_repl(ai_client, config, ui):
    """Main Read-Eval-Print Loop."""
    while True:
        user_input = ui.get_user_input()

        if not user_input:
            continue

        # Handle slash commands
        if user_input.startswith("/"):
            should_continue = handle_command(user_input, ai_client, config, ui)
            if not should_continue:
                break
            continue

        # Send to AI
        collected_text = []

        with ui.show_thinking():
            events = list(ai_client.send_message(user_input))

        for event in events:
            event_type = event[0]

            if event_type == "tool_call":
                _, name, args = event
                ui.show_tool_call(name, args)

            elif event_type == "tool_result":
                _, name, result = event
                ui.show_tool_result(name, result)

            elif event_type == "text":
                _, text = event
                collected_text.append(text)

            elif event_type == "usage":
                _, pt, ct = event
                ui.show_token_usage(pt, ct)

            elif event_type == "error":
                _, msg = event
                ui.show_error(msg)

        # Show the final AI text response
        if collected_text:
            ui.show_ai_response("\n".join(collected_text))


def main():
    """Main entry point."""
    # Check deps first
    check_dependencies()

    # Import after dependency check
    from config import Config
    from console_ui import SelfCodeUI
    from ai_client import AIClient

    ui = SelfCodeUI()
    ui.show_banner()

    # Setup or login
    config = Config()
    try:
        if not config.is_configured:
            config.setup(ui)
        else:
            config.login(ui)
    except SystemExit:
        return
    except KeyboardInterrupt:
        ui.console.print("\n")
        ui.show_goodbye()
        return

    # Initialize AI client
    try:
        ai_client = AIClient(api_key=config.get_api_key(), model=config.model)
        ui.show_info("Detecting best model for your API key...")
        ai_client.detect_model(ui)
        ui.show_welcome(ai_client.model, config.email)

        # Save detected model for next time
        if config.model == "auto":
            config.update_model(ai_client.model)

    except Exception as e:
        ui.show_error(f"Failed to initialize AI: {e}")
        ui.show_info("Check your API key and internet connection.")
        return

    # Run the REPL
    try:
        run_repl(ai_client, config, ui)
    except KeyboardInterrupt:
        pass
    finally:
        ui.show_goodbye()


if __name__ == "__main__":
    main()
