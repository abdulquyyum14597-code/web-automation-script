# Contributing to webctl

Bug reports, fixes and documentation changes are welcome.

## Reporting a bug

Open an issue with the command you ran, what you expected, what happened, and your operating system, Python version and Chrome version. `~/.webctl/daemon.log` often has the cause. Remove anything private before you paste from it.

If you found a way around a guardrail, include the smallest page that shows it. A new case in `benchmarks/guardrails.py` is ideal. If it could expose someone's logins or secrets, use "Report a vulnerability" on the Security tab if it is there. Otherwise open an issue that says only that you found a security problem, without the details.

## Changing the code

```bash
git clone https://github.com/abdulquyyum14597-code/web-automation-script
cd web-automation-script
pip install -e ".[test]"
python -m pytest
```

- For a bug fix, add a test that fails without the fix.
- For a new command or a new dependency, open an issue first. webctl stays small enough to read in one sitting.
- If you touch `guard.py`, `daemon.py` or the approval flow, also run `python benchmarks/guardrails.py`. It needs Chrome and takes about a minute. Three "Normal use" cases are known to fail, so check that no others do.
- Keep each pull request to one change.

## AI-assisted changes

They are welcome. Say which tool you used, and test the change before you send it.
