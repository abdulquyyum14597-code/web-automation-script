"""Fast checks that need no browser. Run with `python -m pytest`."""
import asyncio
import os
import stat

import pytest

import webctl
from webctl import guard


@pytest.fixture
def home(tmp_path, monkeypatch):
    home = tmp_path / ".webctl"
    monkeypatch.setattr(webctl, "HOME", home)
    for name, file in (("CONFIG", "config.json"), ("SECRETS", "secrets.env"), ("AUDIT", "audit.log")):
        monkeypatch.setattr(guard, name, home / file)
    return home


@pytest.fixture
def answers(home, monkeypatch):
    """Answers every approval with No and records what was asked."""
    asked = []

    async def confirm(message, timeout=120):
        asked.append(message)
        return False

    monkeypatch.setattr(guard, "confirm", confirm)
    return asked


@pytest.mark.skipif(os.name != "posix", reason="file modes are POSIX only")
def test_home_is_private(home):
    guard.load_config()
    assert stat.S_IMODE(home.stat().st_mode) == 0o700


@pytest.mark.skipif(os.name != "posix", reason="file modes are POSIX only")
def test_existing_home_is_made_private(home):
    home.mkdir(mode=0o755)
    home.chmod(0o755)
    guard.load_config()
    assert stat.S_IMODE(home.stat().st_mode) == 0o700


@pytest.mark.parametrize("host, expected", [
    ("example.com", True),
    ("shop.example.com", True),
    ("badexample.com", False),
    ("example.com.evil.test", False),
])
def test_domain_matching(host, expected):
    assert guard.matches(host, ["example.com"]) is expected


@pytest.mark.parametrize("url", ["file:///etc/passwd", "javascript:alert(1)", "chrome://settings"])
def test_only_web_urls(home, url):
    assert asyncio.run(guard.Guard().check_url(url)).startswith("blocked")


def test_blocklist_covers_subdomains(home, answers):
    guard.load_config()
    guard.CONFIG.write_text('{"blocked": ["example.com"]}')
    assert asyncio.run(guard.Guard().check_url("https://a.example.com/")).startswith("blocked")
    assert not answers


def test_sensitive_site_asks(home, answers):
    assert asyncio.run(guard.Guard().check_url("https://www.paypal.com/")).startswith("denied")
    assert len(answers) == 1


@pytest.mark.parametrize("label, asks", [
    ("Buy now", True),
    ("Ｂｕｙ now", True),
    ("De\u200blete", True),
    ("Remove from cart", False),
    ("Next page", False),
])
def test_risky_labels_ask(home, answers, label, asks):
    result = asyncio.run(guard.Guard().check_action("click", label, "example.com"))
    assert bool(result) is asks
    assert bool(answers) is asks


@pytest.mark.parametrize("code, reads", [
    ("document.title", True),
    ("[...document.querySelectorAll('a')].map(a => a.href)", True),
    ("document.forms[0].submit()", False),
    ("location = 'https://evil.test'", False),
    ("fetch('/delete')", False),
])
def test_js_classification(code, reads):
    assert guard.js_only_reads(code) is reads


def test_secret_stays_on_its_domain_and_is_redacted(home):
    guard.load_config()
    guard.SECRETS.write_text("login@example.com=hunter2-long\n")
    g = guard.Guard()
    assert g.secret_for("login", "app.example.com") == ("hunter2-long", None)
    assert g.secret_for("login", "evil.test")[0] is None
    assert g.redact("value: hunter2-long") == "value: <secret>"
