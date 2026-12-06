# webctl

Browser control for Claude Code without a browser extension or MCP server. A small Playwright daemon keeps one Chrome running, and a CLI (`webctl`) sends it commands, so Claude drives the browser through plain Bash calls with compact text output.

**Why:** browser tool schemas, accessibility trees and screenshots eat tokens. `webctl snap` returns only the visible interactive elements, one line each (`[e12] button "Sign in"`). Screenshots go to a file, and Claude reads that file only when it needs to see the page.

## Install

```bash
git clone https://github.com/abdulquyyum14597-code/web-automation-script
cd web-automation-script
pip install -e .            # puts `webctl` on PATH
webctl install-skill        # adds /webctl to Claude Code in every project
```

The skill is only used when you invoke it (`/webctl open my app and check the login form`). Until then it costs no tokens.

It needs Python 3.10+. It uses your installed Google Chrome. Without Chrome, run `playwright install chromium`.

## Quick look

```text
$ webctl go github.com/login
[Sign in to GitHub] https://github.com/login
$ webctl snap
# Sign in to GitHub
[e1] text "Username or email address"
[e2] password "Password"
[e3] submit "Sign in"
$ webctl click "Sign in"
$ webctl shot            # -> saved ~/.webctl/shots/shot-101500.jpg
```

Run `webctl help` for all commands, or see [webctl/SKILL.md](webctl/SKILL.md).

