---
name: webctl
description: Control a real Chrome browser from the shell with the `webctl` CLI - open pages, read them, click, type, log in, take screenshots, read console/network logs, test web apps. Only used when the user invokes /webctl.
disable-model-invocation: true
---

# webctl: browser control via Bash

`webctl` drives one persistent Chrome (its own profile at `~/.webctl/profile`, so logins persist).
The browser starts automatically on the first command. Every command prints compact text.

## Core loop (cheapest first)

1. `webctl go <url>` - navigate (prints `[title] url`).
2. `webctl snap` - visible interactive elements with refs:
   `[e12] button "Sign in"`, `[e3] email "Email" ="a@b.c"`, `[e7] link "Docs" -> /docs`, `# Heading`.
   `webctl find "<text>"` lists only matching elements (whole page): use it when you know what you want.
3. Act on refs: `webctl click e12`, `webctl type e3 "hello" [--enter]`, `webctl select e5 "Option"`.
   `click` also takes visible text (`webctl click "Sign in"`) or coordinates (`webctl click 640,400`).
4. Re-`snap` only when the page changed meaningfully. Refs stay valid until the page navigates.

Prefer `snap` / `find` / `text` over screenshots: text costs far fewer tokens.
Use `webctl shot` (prints a JPEG path, then Read it) only when layout or visuals matter.

