"""`webctl` command: parses args and forwards them to the daemon (starting it if needed)."""
import argparse
import json
import os
import shlex
import shutil
import socket
import subprocess
import sys
import time
from importlib import resources

from . import HOME, private_home
from .daemon import STATE


def build_parser():
    p = argparse.ArgumentParser(prog="webctl", description="Token-cheap browser control. Run `webctl help` for the list.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def cmd(name, help, *args):
        s = sub.add_parser(name, help=help)
        for a in args:
            s.add_argument(*a[0], **a[1])
        return s

    A = lambda *flags, **kw: (flags, kw)
    cmd("start", "start the browser (auto-starts on first command anyway)")
    cmd("stop", "close the browser")
    cmd("status", "current tab url/title")
    cmd("go", "navigate to a URL", A("url"))
    cmd("back", "history back")
    cmd("forward", "history forward")
    cmd("reload", "reload page")
    cmd("snap", "list visible interactive elements with refs (e12)",
        A("--all", action="store_true", help="whole page, not just viewport"),
        A("--max", type=int, default=150))
    cmd("find", "like snap, but only elements whose role/name contains TEXT", A("query"),
        A("--max", type=int, default=30))
    cmd("text", "readable page text (truncated)", A("--max", type=int, default=4000),
        A("--offset", type=int, default=0), A("--ref", help="only this element"))
    cmd("click", "click a ref (e12), coordinates (x,y) or visible text", A("target"),
        A("--double", action="store_true"), A("--right", action="store_true"))
    cmd("type", "fill a field", A("ref"), A("text"), A("--enter", action="store_true"),
        A("--append", action="store_true", help="type key by key instead of replacing"))
    cmd("secret", "fill a field from ~/.webctl/secrets.env without revealing it", A("ref"), A("name"),
        A("--enter", action="store_true"))
    cmd("select", "choose a <select> option by label or value", A("ref"), A("value"))
    cmd("press", "press a key, e.g. Enter, Escape, Control+a", A("key"))
    cmd("hover", "hover a ref, x,y or text", A("target"))
    cmd("scroll", "scroll the page or a ref into view", A("direction", nargs="?", default="down", choices=["down", "up"]),
        A("--amount", type=int, default=600), A("--ref"))
    cmd("wait", "wait for text/url/time (default: network idle)", A("--text"), A("--gone"), A("--url"),
        A("--ms", type=int), A("--timeout", type=int, default=15000))
    cmd("shot", "save a screenshot (JPEG) and print its path", A("--full", action="store_true"), A("--ref"),
        A("--out"), A("--quality", type=int, default=60))
    cmd("js", "evaluate JavaScript in the page", A("code"))
    cmd("console", "recent console messages", A("--pattern"), A("--clear", action="store_true"),
        A("--limit", type=int, default=40))
    cmd("net", "recent network responses", A("--pattern"), A("--clear", action="store_true"),
        A("--limit", type=int, default=40))
    cmd("tabs", "list tabs (* = active)")
    cmd("tab", "switch to tab N", A("index", type=int))
    cmd("newtab", "open a tab", A("url", nargs="?"))
    cmd("close", "close tab N (default active)", A("index", type=int, nargs="?"))
    cmd("upload", "set files on a file input (asks the user)", A("ref"), A("paths", nargs="+"))
    cmd("login", "open URL and let the human log in; Claude never sees the password", A("url"))
    cmd("run", "run many commands, one per line, from a file or stdin (-)", A("file", nargs="?", default="-"))
    cmd("install-skill", "install the Claude Code skill to ~/.claude/skills/webctl")
    cmd("help", "list commands")
    return p


LOCAL_ONLY = {"start", "run", "install-skill", "help"}


def connect_info():
    try:
        info = json.loads(STATE.read_text())
        with socket.create_connection(("127.0.0.1", info["port"]), timeout=2):
            return info
    except Exception:
        return None


def ensure_daemon():
    if info := connect_info():
        return info
    private_home()
    STATE.unlink(missing_ok=True)
    flags = 0x00000008 | 0x00000200 | 0x08000000 if sys.platform == "win32" else 0  # detached, no window
    log = open(HOME / "daemon.log", "w")
    subprocess.Popen([sys.executable, "-m", "webctl.daemon"], stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                     creationflags=flags, start_new_session=sys.platform != "win32", close_fds=True)
    for _ in range(150):
        time.sleep(0.2)
        if info := connect_info():
            return info
    sys.exit(f"error: browser did not start; see {HOME / 'daemon.log'}")


def send(cmd, args):
    info = ensure_daemon()
    with socket.create_connection(("127.0.0.1", info["port"]), timeout=1000) as s:
        s.sendall((json.dumps({"token": info["token"], "cmd": cmd, "args": args}) + "\n").encode())
        data = s.makefile("rb").readline()
    return json.loads(data)


def run_one(parser, argv):
    ns = vars(parser.parse_args(argv))
    cmd = ns.pop("cmd")
    if cmd == "help":
        parser.print_help()
        return True
    if cmd == "start":
        ensure_daemon()
        print("browser running")
        return True
    if cmd == "install-skill":
        dest = os.path.join(os.path.expanduser("~"), ".claude", "skills", "webctl")
        os.makedirs(dest, exist_ok=True)
        with resources.as_file(resources.files("webctl") / "SKILL.md") as src:
            shutil.copy(src, os.path.join(dest, "SKILL.md"))
        print(f"installed skill to {dest}")
        return True
    if cmd == "run":
        lines = (sys.stdin if ns["file"] == "-" else open(ns["file"], encoding="utf-8")).read().splitlines()
        for line in lines:
            line = line.lstrip("﻿")  # PowerShell pipes add a BOM
            if line.strip() and not line.lstrip().startswith("#"):
                print(f"> {line.strip()}")
                if not run_one(parser, shlex.split(line, posix=True)):
                    return False
        return True
    if cmd == "stop" and not connect_info():
        print("not running")
        return True
    if cmd == "find":
        cmd, ns = "snap", {"query": ns["query"], "max": ns["max"], "all": True}
    resp = send(cmd, ns)
    print(resp["out"])
    return resp["ok"]


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")  # page text can be any language
    sys.exit(0 if run_one(build_parser(), sys.argv[1:]) else 1)


if __name__ == "__main__":
    main()
