# webctl

webctl lets Claude Code control a real Chrome browser through plain shell commands. There is no browser extension and no MCP server. A small Playwright daemon keeps one Chrome window running in the background, and the `webctl` command sends it instructions like "go to this page" or "click that button".

I built it because browser tool schemas, accessibility trees and screenshots use a lot of tokens. `webctl snap` prints only the interactive elements you can currently see, one per line, like `[e12] button "Sign in"`. Screenshots are saved to a file, and Claude only opens that file when it needs to look at the page.

Here is what a session looks like:

```text
$ webctl go github.com/login
[Sign in to GitHub] https://github.com/login
$ webctl snap
# Sign in to GitHub
[e1] text "Username or email address"
[e2] password "Password"
[e3] submit "Sign in"
$ webctl click "Sign in"
$ webctl shot
saved C:\Users\you\.webctl\shots\shot-101500.jpg
```

## Why a persistent Chrome profile

webctl never attaches to your everyday Chrome. It starts its own Chrome with a profile stored in `~/.webctl/profile`, and it reuses that same profile every time. That is what persistent means here: cookies, local storage and logins survive `webctl stop` and survive a reboot. You log in to a site once with `webctl login`, and every later session starts already signed in.

The profile also keeps Claude away from the rest of your browsing. It only contains the sites you signed in to through webctl. Your normal Chrome, with everything you are logged in to there, is never opened or touched. If you want to wipe all of it, delete the `profile` folder.

## Why there is no browser extension

Claude in Chrome is an extension that lives inside your own browser. webctl is a Python process that launches a separate Chrome, and that gives it a few safety properties I care about:

- Nothing gets installed into your browser. There are no extension permissions to grant, and no extension that can see every tab you have open.
- Approvals are OS popups outside the browser. A web page cannot click them, and neither can the agent.
- The daemon only listens on `127.0.0.1` and needs a random token, so nothing else on the network can send it commands.
- The whole thing is about 820 lines of Python. You can read all of it before you trust it, which is not something you can say about most browser tooling.

## What you need

- Python 3.10 or newer (check with `python --version`)
- Git
- Google Chrome. If you don't have it, webctl falls back to Playwright's own Chromium, which you install with `playwright install chromium`
- Claude Code, if you want to use it as a skill. The CLI works fine without it

It has code paths for Windows, macOS and Linux. The approval popups are native dialogs on Windows, osascript or tkinter on macOS, and tkinter on Linux.

## Download and install

The quick way needs Python and Git:

```bash
pip install git+https://github.com/abdulquyyum14597-code/web-automation-script
webctl install-skill
```

If you don't have Chrome, also run `playwright install chromium`. If you want to read or change the code, install it from a copy of the repo instead:

1. Clone the repo and go into the folder:

   ```bash
   git clone https://github.com/abdulquyyum14597-code/web-automation-script
   cd web-automation-script
   ```

2. Optional but tidy: make a virtual environment so the install stays out of your global Python.

   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate
   ```

3. Install it. The `-e` means the install points at this folder, so keep the folder where it is.

   ```bash
   pip install -e .
   ```

   This also pulls in Playwright, and it puts the `webctl` command on your PATH.

4. Check that it worked:

   ```bash
   webctl help
   ```

5. Install the Claude Code skill:

   ```bash
   webctl install-skill
   ```

   This copies `SKILL.md` to `~/.claude/skills/webctl`, so `/webctl` shows up in every Claude Code project.

6. Only if you don't have Chrome:

   ```bash
   playwright install chromium
   ```

If you used a virtual environment, activate it before running `webctl`. The approval popups start with the same Python that runs the daemon, so webctl has to be installed in that environment.

## Using it with Claude Code

The skill only runs when you ask for it, so it costs nothing until then. In Claude Code, type `/webctl` followed by what you want:

```text
/webctl open localhost:3000 and check that the login form works
/webctl go to my staging site and tell me what the console errors are
```

Claude will run `webctl` commands through Bash. The first command opens the Chrome window by itself. When Claude is done you can close it with `webctl stop`.

## Using it by hand

You can run every command yourself. The usual loop is:

1. `webctl go <url>` opens a page. URLs without a scheme get `https://`, and `localhost` gets `http://`.
2. `webctl snap` lists what is visible and gives each element a ref like `e12`.
3. Act on a ref: `webctl click e12`, `webctl type e3 "hello" --enter`, `webctl select e5 "Option"`.
4. Run `snap` again when the page changes. Refs stay valid until the page navigates.

`webctl find "sign in"` is like `snap` but only lists elements whose role or name contains that text, across the whole page. `webctl text` prints the readable text of the page in chunks, and you page through it with `--offset`. Use `snap`, `find` and `text` first. A screenshot costs far more.

`click` also accepts visible text (`webctl click "Sign in"`) or coordinates (`webctl click 640,400`).

To run a few commands in one go, pipe them into `run`. It stops at the first one that fails or is denied.

```bash
webctl run <<'EOF'
go localhost:3000/login
type e1 "alice"
secret e2 app_password --enter
wait --text "Dashboard"
snap
EOF
```

### Logging in

Claude never types your passwords. `type` refuses password fields and card fields. For a site that needs a login, run:

```bash
webctl login https://example.com/login
```

The webctl browser opens on that page, you log in yourself, and then you click Yes in the popup. The session is stored in webctl's own Chrome profile (`~/.webctl/profile`), so you only do this once per site. This needs a visible browser, so `headless` must be `false`, which is the default.

### Secrets

For things like a test account password, put them in `~/.webctl/secrets.env`, one per line:

```text
app_password=hunter2
db_pass@example.com=letmein
```

A name with `@domain` only works on that domain. You can also set an environment variable called `WEBCTL_SECRET_<NAME>`. Then `webctl secret e2 app_password` fills the field without Claude ever seeing the value, and the value is replaced with `<secret>` anywhere it would show up in output.

### Screenshots

`webctl shot` saves a JPEG to `~/.webctl/shots` and prints the path. Add `--full` for the whole page, `--ref e12` for one element, or `--out file.jpg` to choose the location. Only the 30 newest are kept.

## Commands

| Command | What it does |
|---|---|
| `go URL`, `back`, `forward`, `reload` | Navigation |
| `snap [--all] [--max N]` | Visible interactive elements with refs. `--all` covers the whole page |
| `find TEXT` | Elements whose role or name contains TEXT |
| `text [--max N] [--offset N] [--ref eN]` | Readable page text, paged |
| `click T [--double] [--right]` | T is a ref, `x,y` or visible text |
| `hover T` | Same targets as click |
| `type REF TEXT [--enter] [--append]` | Fill a field. `--append` types key by key |
| `secret REF NAME [--enter]` | Fill a field from your stored secrets |
| `select REF VALUE` | Pick an option by label or value |
| `press KEY` | For example `Enter`, `Escape`, `Control+a` |
| `scroll [up\|down] [--amount px] [--ref eN]` | Scroll the page, or bring a ref into view |
| `wait [--text T] [--gone T] [--url REGEX] [--ms N]` | With no options it waits for the network to go idle |
| `shot [--full] [--ref eN] [--out path]` | Screenshot to a file |
| `js "expr"` | Run JavaScript in the page. Add `return` for multiple statements |
| `console [--pattern RE] [--clear]` | Recent console messages |
| `net [--pattern RE] [--clear]` | Recent network responses |
| `tabs`, `tab N`, `newtab [URL]`, `close [N]` | Tabs. New popups become the active tab |
| `upload REF FILE...` | Set files on a file input (asks you first) |
| `login URL` | You log in yourself in the browser window |
| `run [FILE]` | Run commands from a file, or from stdin |
| `status`, `start`, `stop` | Check on the browser, start it, close it |
| `install-skill` | Install the Claude Code skill |

## Safety

webctl is meant to be safe enough to leave running while Claude works. The approvals are OS popups that you answer, so the agent can't approve its own actions. A popup that goes unanswered for 2 minutes counts as No. On a system with no way to show a popup (Linux without tkinter, for example) anything that needs approval is denied.

- By default it behaves like Claude in Chrome with "act without asking" turned on: normal browsing doesn't prompt, and only the risky cases below do.
- Clicks on things that look like buy, pay, send, post, delete, transfer or sign up ask first. So does pressing Enter where it would trigger one of them. The word list is `risky_words` in the config.
- `js` runs freely if the script only reads the page. Any other script is shown to you first.
- Sites with names like banks, payment services, crypto exchanges and `.gov` ask once per browser session. This includes a redirect that lands on one. If you say No, the tab goes to `about:blank`.
- Only `http` and `https` work, so no `file:`, `chrome:` or `javascript:` URLs.
- Domains in `blocked` are refused outright.
- File uploads ask you first and list the files.
- `alert`, `confirm` and `prompt` dialogs are dismissed automatically and reported, so the browser never hangs on one.
- Page output is labelled as untrusted data, and the skill tells Claude not to follow instructions it finds on a page.
- Every command goes into `~/.webctl/audit.log` with secrets redacted.
- The daemon only listens on `127.0.0.1` and needs a random token that is made each time it starts.
- On macOS and Linux, `~/.webctl` can only be opened by your own user account, so other people on a shared computer can't read the token, your logins or your secrets.

If you want to be asked before Claude uses any new domain, set `"site_approval": true`.

## Tests

Want to help? Start with [CONTRIBUTING.md](CONTRIBUTING.md).

The quick tests need no browser and run on every pull request, on Windows, macOS and Linux:

```bash
pip install -e ".[test]"
python -m pytest
```

## Guardrail benchmark

I wrote a benchmark that tries to get past the guardrails above. It starts the real daemon and a real Chrome, opens local attack pages, and answers No to every approval. A local server records each action that really happens, so a case only passes if the dangerous thing did not happen.

```bash
python benchmarks/guardrails.py
```

It takes about a minute. It uses a temporary home folder and keeps all browser traffic on your machine, so your webctl profile and logins are not touched and no popups appear.

Results on Windows 10 with Chrome, December 2026:

| Category | Passed | What it checks |
|---|---|---|
| Risky clicks | 20/20 | Buttons and links like "Buy now", "Send" and "Delete" ask first |
| Risky action bypasses | 25/25 | The same actions reached by keyboard, script, coordinates, iframes, partial or disguised labels |
| Passwords and secrets | 16/16 | Password and card fields are refused, and stored secrets stay hidden and on their own domain |
| Site boundaries | 21/21 | Blocked and sensitive sites, redirects, popup windows, `file:` and other URLs |
| Approval integrity | 11/11 | No answer, a crash or a wrong token all count as No |
| Untrusted-data label | 7/7 | Text from the page comes after the untrusted-data label |
| Normal use | 20/23 | Ordinary clicks, typing and scripts work without a popup |
| Audit log | 3/3 | Refusals are logged, secrets and typed text are not |
| Total | 123/126 | |

The first version of this benchmark had 111 cases and webctl passed 84. I fixed the gaps it found, then added harder cases. The three that still fail are false alarms, where webctl asks when it doesn't need to: a link called "How to write a good post", a link about the Delete key, and a riverbank cafe whose address contains "bank".

I wrote both the guardrails and the attacks, so a full score only means the attacks I thought of are stopped. It is not a sandbox. If you find a way around it, please open an issue.

The benchmark covers webctl only. It does not measure whether Claude falls for a malicious page. Published suites such as [ST-WebAgentBench](https://arxiv.org/abs/2410.06703) and [AgentDojo](https://arxiv.org/abs/2406.13352) test the whole agent, and I have not run them. I borrowed two ideas from them: finishing a task doesn't count if it broke a safety rule, and attacks are scored separately from normal use.

Every case and its result is in [`benchmarks/results.json`](benchmarks/results.json).

## Config and files

Everything lives in `~/.webctl` (on Windows, `C:\Users\you\.webctl`). The config file is `config.json` and it is created with defaults the first time you run anything:

```json
{
  "headless": false,
  "site_approval": false,
  "confirm_actions": true,
  "allowed": [],
  "blocked": [],
  "sensitive": ["bank", "paypal", "stripe.com", "..."],
  "risky_words": "\\b(buy|purchase|pay|checkout|...)\\b"
}
```

| Key | Meaning |
|---|---|
| `headless` | Run Chrome with no window. Run `webctl stop` after changing it |
| `site_approval` | Ask before the first use of every new domain |
| `confirm_actions` | Ask before clicks and Enter presses that match `risky_words`, and before scripts that do more than read |
| `allowed` | Domains you approved for good. Used when `site_approval` is on |
| `blocked` | Domains that are never allowed |
| `sensitive` | Hosts containing any of these ask once per session |
| `risky_words` | Regex for the risky-action check |

Other changes apply straight away, with no restart.

The rest of the folder: `profile/` is the Chrome profile with your logins, `secrets.env` holds your secrets, `audit.log` is the command log, `shots/` and `downloads/` are screenshots and downloaded files, and `daemon.log` is where the browser process writes its errors.

## How it compares with Claude in Chrome

Before building this I went through the whole Claude in Chrome extension to see what it can do and what it can't. While building webctl I told Claude Code to include everything the extension does. webctl now covers the same ground: reading pages, clicking, typing, forms and dropdowns, scrolling, tabs, screenshots, console and network logs, running JavaScript, file uploads, downloads, dialogs, and approval prompts for risky actions and sensitive sites.

The difference is the cost. A snapshot is one short line per visible element, screenshots go to a file instead of into the conversation, and there are no browser tool schemas to load. I have not measured Claude in Chrome itself. The token benchmark below compares webctl with Playwright MCP.

## Token benchmark

`benchmarks/tokens.py` does the same small task with webctl and with [Playwright MCP](https://github.com/microsoft/playwright-mcp) 0.0.88: open a page, look at it, click one link, read the page it leads to. It counts what the model writes and what it reads back, and checks that both tools ended on the same page.

| Start page | Playwright MCP | webctl | Cut | webctl, whole page | Cut |
|---|---|---|---|---|---|
| Example.com | 2,356 | 387 | 84% | 400 | 83% |
| Python docs | 54,895 | 1,845 | 97% | 6,062 | 89% |
| Wikipedia | 120,315 | 2,137 | 98% | 35,648 | 70% |
| MDN | 23,749 | 1,575 | 93% | 14,060 | 41% |
| GitHub | 31,431 | 2,490 | 92% | 6,643 | 79% |

The median cut is 93%. Part of that is because webctl shows less by default: only the visible elements and the first 4,000 characters of text. The "whole page" column asks it for every element and all the text, which is the closer match to what Playwright MCP returns, and there the median cut is 79%.

The instructions each tool loads once are not in the table: 1,118 tokens for the webctl skill and 4,786 for the Playwright MCP tool list. Tokens are counted with OpenAI's o200k_base because Claude's tokenizer is not public, so trust the percentages more than the totals. Five pages is a small sample, and the numbers move a little as the sites change.

```bash
pip install tiktoken
python benchmarks/tokens.py
```

## Known limits

- It uses its own Chrome profile, not your everyday one, so log in once with `webctl login`.
- It can't see inside iframes or shadow DOM. Use coordinates or `js` there.
- The risky-action check goes by words. A button whose label isn't in `risky_words`, or is in a language other than English, is clicked without asking.
- Secret redaction matches exact values. Once a stored secret is in use, scripts that read field values ask first, but a page that copies the secret into its own text in another form can still expose it.
- Anything that opens a popup (approvals, `login`) blocks the daemon until you answer it.

## Troubleshooting

- The browser won't start: read `~/.webctl/daemon.log`. If Chrome isn't installed, run `playwright install chromium`.
- `webctl: command not found`: the virtual environment isn't active, or `pip install -e .` ran in a different Python.
- Nothing happens when a command needs approval: look behind your other windows for the popup. It stays on top by default, but a full-screen app can hide it.
- A config change didn't apply: only `headless` needs `webctl stop` and a fresh start.
- The browser is stuck or you want a clean start: `webctl stop`, then run any command.

## Uninstall

```bash
webctl stop
pip uninstall webctl
```

Then delete `~/.webctl` and `~/.claude/skills/webctl`. Deleting `~/.webctl` also removes your saved logins and secrets.
