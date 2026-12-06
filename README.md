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

## What you need

- Python 3.10 or newer (check with `python --version`)
- Git
- Google Chrome. If you don't have it, webctl falls back to Playwright's own Chromium, which you install with `playwright install chromium`
- Claude Code, if you want to use it as a skill. The CLI works fine without it

It has code paths for Windows, macOS and Linux. The approval popups are native dialogs on Windows, osascript or tkinter on macOS, and tkinter on Linux.

## Download and install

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

