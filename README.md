# webctl

Browser control for Claude Code without a browser extension or MCP server. A small Playwright daemon keeps one Chrome running, and a CLI (`webctl`) sends it commands, so Claude drives the browser through plain Bash calls with compact text output.

**Why:** browser tool schemas, accessibility trees and screenshots eat tokens. `webctl snap` returns only the visible interactive elements, one line each (`[e12] button "Sign in"`). Screenshots go to a file, and Claude reads that file only when it needs to see the page.

