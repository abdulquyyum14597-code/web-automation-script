"""webctl: token-cheap browser control for Claude Code."""
import os
from pathlib import Path

HOME = Path.home() / ".webctl"


def private_home():
    """Create HOME so that other users of this computer can't read the token, logins or secrets in it."""
    HOME.mkdir(exist_ok=True)
    if os.name == "posix":  # Windows user folders are already private
        HOME.chmod(0o700)
