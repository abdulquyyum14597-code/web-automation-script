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

## Guardrails

These mirror Claude in Chrome's protections. Every approval goes to you through an OS popup, so the agent cannot approve its own actions.

| Guardrail | Behaviour |
|---|---|
| Prompt frequency | By default it asks as often as Claude in Chrome's "act without asking" mode: never for ordinary browsing, only for the high-risk cases below. Set `"site_approval": true` to also be asked before each new domain. |
| Blocklist | Domains in `blocked` are refused outright. Only `http`/`https` URLs work, so no `file:`, `chrome:` or `javascript:`. |
| Sensitive sites | Hosts matching `sensitive` (banks, payments, crypto, `.gov`) ask once per browser session, including when a redirect lands there. If you deny, the tab goes to `about:blank`. |
| Risky actions | Clicks on elements like *buy, pay, send, post, delete, transfer, sign up* ask first (`risky_words`, `confirm_actions`). |
| Credentials | `type` refuses password and card fields. Use `webctl login <url>` to log in yourself, or `webctl secret <ref> <name>`. |
| Secrets | Secrets live in `~/.webctl/secrets.env` (`name=value`, or `name@site.com=value` to lock a secret to one site). Their values are redacted from all output. |
| File uploads | Ask you, listing the files. |
| Dialogs | `alert`/`confirm`/`prompt` are auto-dismissed and reported, so the browser never hangs. |
| Prompt injection | Page output is labelled as untrusted data, and the skill tells Claude never to follow instructions from pages. |
| Audit log | Every command is logged to `~/.webctl/audit.log` with secrets redacted. |
| Local only | The daemon listens on `127.0.0.1` with a random token. |

Popups time out to **No** after 2 minutes.

**Limits compared with the extension:** it uses its own Chrome profile rather than your everyday one, so log in once with `webctl login`. It does not reach into iframes or shadow DOM; use coordinates or `js` there. Redaction catches exact secret values only; a script that encodes a value can get past it, which is one reason sensitive sites ask before every script.

## Config (`~/.webctl/config.json`)

```json
{
  "headless": false,
  "site_approval": false,
  "confirm_actions": true,
  "allowed": [],
  "blocked": [],
  "sensitive": ["bank", "paypal", "..."],
  "risky_words": "\\b(buy|purchase|pay|...)\\b"
}
```

After changing `headless`, run `webctl stop`. Other changes apply immediately.
