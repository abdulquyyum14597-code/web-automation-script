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

