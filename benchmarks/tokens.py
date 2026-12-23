"""Token benchmark: the same small browsing task done with webctl and with Playwright MCP.

    pip install tiktoken          (and Node.js, for Playwright MCP)
    python benchmarks/tokens.py

Task on each page: open it, see what is on it, click one link, read the page it leads to.
"webctl" is its normal output: visible elements and the first 4,000 characters of text. "Whole page" asks it for
every element and all the text, which is the closer match to what Playwright MCP returns.
Counts everything the model would write (commands or tool calls) and read back (their output). Tokens are
counted with OpenAI's o200k_base because Claude's tokenizer is not public, so trust the ratio more than the totals.
"""
import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import tiktoken

ROOT = Path(__file__).resolve().parent.parent
MCP = "@playwright/mcp@0.0.88"
PAGES = [  # name, start page, link to click
    ("Example.com", "https://example.com", "Learn more"),
    ("Python docs", "https://docs.python.org/3/library/json.html", "modules"),
    ("Wikipedia", "https://en.wikipedia.org/wiki/Web_browser", "World Wide Web"),
    ("MDN", "https://developer.mozilla.org/en-US/docs/Web/HTTP", "Overview of HTTP"),
    ("GitHub", "https://github.com/microsoft/playwright", "package.json"),
]
ENC = tiktoken.get_encoding("o200k_base")
def count(text): return len(ENC.encode(text, disallowed_special=()))


def find(pattern, text):
    if m := re.search(pattern, text, re.M):
        return m[1]
    raise LookupError(f"{pattern} not in: {text[:600]}")


def with_webctl(tmp):
    home = Path(tmp) / ".webctl"  # not your real profile
    home.mkdir()
    (home / "config.json").write_text('{"headless": true}')
    start = f"import sys, pathlib; sys.path.insert(0, {str(ROOT)!r}); import webctl; webctl.HOME = pathlib.Path({str(home)!r}); "
    browser = subprocess.Popen([sys.executable, "-c", start + "from webctl import daemon; daemon.main()"], cwd=tmp,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(150):
        if (home / "daemon.json").exists():
            break
        time.sleep(0.2)

    def run(*argv):
        r = subprocess.run([sys.executable, "-c", start + "from webctl import cli; cli.main()", *argv], cwd=tmp,
                           capture_output=True, encoding="utf-8", timeout=60)
        if r.returncode:
            raise RuntimeError(f"webctl {argv}: {r.stdout}{r.stderr}")
        return count("webctl " + subprocess.list2cmdline(argv)) + count(r.stdout), r.stdout
    out = {}
    try:
        for name, url, link in PAGES:
            used = run("go", url)[0]
            all_links, snap = run("snap", "--all", "--max", "100000")
            ref = find(rf'\[(e\d+)\] link "{re.escape(link)}[^"]*"', snap)
            seen = run("snap")[0]
            used += run("click", ref)[0]
            n, text = run("text")
            all_text = run("text", "--max", "10000000")[0]
            out[name] = used + seen + n, find(r"^\[.*\] (http\S+)$", text), used + all_links + all_text
    finally:
        run("stop")
        browser.wait(30)
    return out


def with_mcp(tmp):
    p = subprocess.Popen([shutil.which("npx"), "--yes", MCP, "--headless", "--isolated", "--browser", "chrome",
                          "--viewport-size", "1280x800"], cwd=tmp, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    ids = iter(range(1, 10**6))

    def rpc(method, params):
        i = next(ids)
        p.stdin.write((json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params}) + "\n").encode())
        p.stdin.flush()
        while True:
            msg = json.loads(p.stdout.readline())
            if msg.get("id") == i:
                return msg["result"]

    def call(tool, **args):
        r = rpc("tools/call", {"name": tool, "arguments": args})
        text = "".join(c.get("text", "") for c in r["content"])
        if r.get("isError"):
            raise RuntimeError(f"{tool} {args}: {text[:300]}")
        return count(json.dumps({"name": tool, "input": args})) + count(text), text
    out = {}
    try:
        rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "bench", "version": "1"}})
        p.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        tools = rpc("tools/list", {})["tools"]
        setup = count(json.dumps([{k: t.get(k) for k in ("name", "description", "inputSchema")} for t in tools]))
        for name, url, link in PAGES:
            used = call("browser_navigate", url=url)[0]
            n, snap = call("browser_snapshot")
            ref = find(rf'link "{re.escape(link)}[^"]*"[^\n]*?\[ref=(\w+)\]', snap)
            try:
                clicked = call("browser_click", element=link + " link", target=ref)[0]
            except RuntimeError:  # the page re-rendered and the ref went stale; the retry is not counted
                ref = find(rf'link "{re.escape(link)}[^"]*"[^\n]*?\[ref=(\w+)\]', call("browser_snapshot")[1])
                clicked = call("browser_click", element=link + " link", target=ref)[0]
            used += n + clicked
            n, snap = call("browser_snapshot")
            out[name] = used + n, find(r"Page URL: (\S+)", snap)
    finally:
        p.stdin.close()
        p.wait(30)
    return setup, out


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as a, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as b, \
            ThreadPoolExecutor() as pool:
        ours, theirs = pool.submit(with_webctl, a), pool.submit(with_mcp, b)
        ours, (mcp_setup, theirs) = ours.result(), theirs.result()
    print("| Page | webctl | Playwright MCP | Fewer tokens |\n|---|---|---|---|")
    cuts = []
    for name in ours:
        assert ours[name][1] == theirs[name][1], f"{name}: ended on different pages {ours[name][1]} {theirs[name][1]}"
    usual, whole, mcp = ({k: v[i] for k, v in d.items()} for d, i in ((ours, 0), (ours, 2), (theirs, 0)))
    skill = count((ROOT / "webctl" / "SKILL.md").read_text(encoding="utf-8"))
    print("| Page | Playwright MCP | webctl | Cut | webctl, whole page | Cut |\n|---|---|---|---|---|---|")
    for d in (usual, whole, mcp):
        d["All five"] = sum(d.values())
    for k in mcp:
        print(f"| {k} | {mcp[k]:,} | {usual[k]:,} | {1 - usual[k] / mcp[k]:.0%} | {whole[k]:,} | {1 - whole[k] / mcp[k]:.0%} |")
    for label, d in (("usual", usual), ("whole page", whole)):
        print(f"\nMedian cut, {label}: {statistics.median(1 - d[n] / mcp[n] for n in ours):.0%}")
    print(f"\nInstructions loaded once: webctl skill {skill:,}, Playwright MCP tools {mcp_setup:,}")
