"""Safety guardrails: site permissions, risky-action confirmation, secrets, audit log.

Approvals are shown to the *human* as an OS popup, so the agent can't approve itself.
`python -m webctl.guard "message"` shows one popup and exits 0 on Yes.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from urllib.parse import urlparse

from . import HOME

CONFIG = HOME / "config.json"
SECRETS = HOME / "secrets.env"
AUDIT = HOME / "audit.log"

DEFAULTS = {
    "headless": False,
    # Defaults match Claude in Chrome's "act without asking" mode: no per-site prompts,
    # but high-risk actions (buy/send/post/delete, uploads) and sensitive sites still ask.
    "site_approval": False,   # true = also ask before the first use of every new domain
    "confirm_actions": True,  # ask before clicks that buy/send/delete/post
    "allowed": [],            # domains approved permanently (used when site_approval is on)
    "blocked": [],            # domains never allowed
    # Hosts containing any of these need approval once per browser session.
    "sensitive": ["bank", "paypal", "stripe.com", "wise.com", "revolut", "venmo", "coinbase",
                  "binance", "kraken", "crypto", ".gov", "hmrc", "irs."],
    "risky_words": r"\b(buy|purchase|pay|checkout|check out|place order|order now|transfer|withdraw|"
                   r"send|post|publish|tweet|reply|delete|deactivate|close account|create account|"
                   r"sign up|cancel subscription|unsubscribe|confirm payment)\b",
}
LOCAL = {"localhost", "127.0.0.1", "::1"}


def load_config():
    HOME.mkdir(exist_ok=True)
    if not CONFIG.exists():
        CONFIG.write_text(json.dumps(DEFAULTS, indent=2))
    return {**DEFAULTS, **json.loads(CONFIG.read_text(encoding="utf-8-sig"))}


def host_of(url):
    return (urlparse(url).hostname or "").lower()


def matches(host, domains):
    return any(host == d or host.endswith("." + d) for d in domains)


async def confirm(message, timeout=120):
    """Ask the human via an OS popup. Times out to 'No'."""
    flags = 0x08000000 if sys.platform == "win32" else 0  # no console window
    proc = await asyncio.create_subprocess_exec(sys.executable, "-m", "webctl.guard", message, creationflags=flags)
    try:
        return await asyncio.wait_for(proc.wait(), timeout) == 0
    except asyncio.TimeoutError:
        proc.kill()
        return False


class Guard:
    def __init__(self):
        self.session = set()  # hosts approved for this browser session
        self.secrets = {}

    @property
    def cfg(self):
        return load_config()  # re-read so manual edits apply immediately

    def sensitive(self, host):
        return any(p in host for p in self.cfg["sensitive"])

    async def check_url(self, url):
        """Return an error string if the agent may not use this URL, else None."""
        if url in ("about:blank", ""):
            return None
        u = urlparse(url)
        if u.scheme not in ("http", "https"):
            return f"blocked: '{u.scheme}:' URLs are not allowed"
        cfg, host = self.cfg, host_of(url)
        if matches(host, cfg["blocked"]):
            return f"blocked: {host} is on your blocklist"
        if host in LOCAL or host in self.session:
            return None
        sens = self.sensitive(host)
        if not sens and (not cfg["site_approval"] or matches(host, cfg["allowed"])):
            return None
        note = ("\n\nThis looks like a SENSITIVE site (finance/government). You will be asked again "
                "next browser session." if sens else
                "\n\nYes = allow this site from now on (edit ~/.webctl/config.json to revoke).")
        if not await confirm(f"Claude wants to use:\n\n{host}\n\nAllow?{note}"):
            return f"denied: the user did not approve {host}"
        self.session.add(host)
        if not sens:
            cfg["allowed"] = sorted(set(cfg["allowed"]) | {host})
            CONFIG.write_text(json.dumps(cfg, indent=2))
        return None

    async def check_action(self, verb, desc, host):
        """Confirm high-risk actions (buy/send/post/delete...) before they happen."""
        cfg = self.cfg
        if not (cfg["confirm_actions"] and re.search(cfg["risky_words"], desc or "", re.I)):
            return None
        if await confirm(f"Claude wants to {verb}:\n\n\"{(desc or '')[:200]}\"\n\non {host}\n\nAllow?"):
            return None
        return f"denied: the user did not approve '{verb} {desc[:60]}'"

    # --- secrets: values never leave the daemon; output is redacted ---
    def load_secrets(self):
        s = {k[len("WEBCTL_SECRET_"):].lower(): v for k, v in os.environ.items()
             if k.startswith("WEBCTL_SECRET_")}
        if SECRETS.exists():
            for line in SECRETS.read_text(encoding="utf-8-sig").splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    s[k.strip().lower()] = v.strip()
        self.secrets = s
        return s

    def secret_for(self, name, host):
        """Secrets may be bound to a domain as `name@domain=value` in secrets.env."""
        s = self.load_secrets()
        name = name.lower()
        for key, val in s.items():
            base, _, dom = key.partition("@")
            if base == name and (not dom or matches(host, [dom])):
                return val, None
        if any(k.partition("@")[0] == name for k in s):
            return None, f"denied: secret '{name}' is not bound to {host}"
        return None, f"no secret named '{name}' (add it to {SECRETS})"

    def redact(self, text):
        for v in self.secrets.values():
            if len(v) >= 4:
                text = text.replace(v, "<secret>")
        return text

    def audit(self, cmd, args, url, result):
        args = {k: v for k, v in args.items() if k != "text" or cmd != "type"}
        line = json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "cmd": cmd, "args": args,
                           "url": url, "ok": not result.startswith(("error", "denied", "blocked"))})
        with AUDIT.open("a", encoding="utf-8") as f:
            f.write(self.redact(line) + "\n")


def _popup(message):
    if sys.platform == "win32":
        import ctypes
        # MB_YESNO | MB_ICONWARNING | MB_TOPMOST | MB_SETFOREGROUND
        return ctypes.windll.user32.MessageBoxW(0, message, "webctl: approval needed",
                                                0x4 | 0x30 | 0x40000 | 0x10000) == 6
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        return messagebox.askyesno("webctl: approval needed", message)
    except Exception:
        if sys.platform == "darwin":
            r = subprocess.run(["osascript", "-e", f'display dialog {json.dumps(message)} '
                                'buttons {"No","Yes"} default button "No"'], capture_output=True)
            return b"Yes" in r.stdout
        return False  # no way to ask a human: deny


if __name__ == "__main__":
    sys.exit(0 if _popup(sys.argv[1]) else 1)
