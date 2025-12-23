import sys
import signal
from typing import Optional
try:
    import readline
except ImportError:
    import pyreadline3 as readline
class TerminalInterruptHandler:
    def __init__(self):
        self.was_interrupted = False
        self.previous_handler = None
    def __enter__(self):
        self.previous_handler = signal.signal(signal.SIGINT, self._on_interrupt)
        return self
    def __exit__(self, exc_type, exc_val, exc_tb):
        signal.signal(signal.SIGINT, self.previous_handler)
    def _on_interrupt(self, signum, frame):
        self.was_interrupted = True
def read_user_input(simple_text: bool) -> Optional[str]:
    readline.parse_and_bind("tab: complete")
    readline.parse_and_bind("set editing-mode emacs")
    while True:
        try:
            interrupt_handler = TerminalInterruptHandler()
            with interrupt_handler:
                try:
                    command = input("dev@Agent Orchestration Engine:~$ ")
                except EOFError:
                    return None
                if interrupt_handler.was_interrupted:
                    print("[Interrupted] Returning to prompt. (Press CTRL+D to quit)")
                    continue
                cleaned_command = command.lower().strip()
                if cleaned_command in {"exit", "quit"}:
                    return None
                return command.strip()
        except KeyboardInterrupt:
            print("\n[Interrupted] Returning to prompt. (Press CTRL+D to quit)")
            continue
        except Exception as error:
            print(f"\nInput error: {error}")
            continue