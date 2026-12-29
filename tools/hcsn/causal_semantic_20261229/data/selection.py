"""Frozen GitHub issue-selection and source sanitization policy.

Only lookup metadata and normalized token lists leave this step. Never persist
raw payloads, free-form descriptions, user identities or title strings.
"""
import re

REPOS = (
    "pandas-dev/pandas", "scikit-learn/scikit-learn", "matplotlib/matplotlib",
    "scipy/scipy", "pytest-dev/pytest", "jupyterlab/jupyterlab",
    "networkx/networkx", "psf/requests",
)
LABELS = {
    "fix": ("bug",),
    "feat": ("enhancement", "new feature", "feature request", "feature"),
    "docs": ("documentation", "docs"),
    "test": ("test", "tests", "testing"),
}
CAP = 12
SEARCH = 60
BEFORE = "2026-12-25"
FALLBACK = ("TrillionniumFoundation/TrillionniumGame", "TrillionniumFoundation/Trillionnium-World",
            "TrillionniumFoundation/HeptaBao", "TrillionniumFoundation/trillionnium-os",
            "TrillionniumFoundation/hepta-glasses", "TrillionniumFoundation/trillionnium-os-desktop",
            "TrillionniumFoundation/pipecat-rs", "TrillionniumFoundation/CEX")
CONVENTIONAL = re.compile(r"^(fix|feat|docs|test)(?:\([^()\n]*\))?!?\s*[:：]\s*(\S.*)$", re.I)
# Suppress template headings before lexical processing. Consume repeated tags.
TAG = re.compile(r"^\s*(?:\[[^\]]{0,100}\]|\([^()]{1,70}\)|"
                 r"(?:bug(?:\s+report)?|fix(?:es)?|bugfix|enh(?:ancement)?|fr|rfe|feat(?:ure)?"
                 r"(?:\s+request)?|new\s+feature|doc(?:s|umentation)?|test(?:s|ing)?|tst|"
                 r"error|impr|perf|maint|ci|refactor|chore|build|style|proposal|request)"
                 r"\b(?:\([^()]*\))?!?)\s*[:：\-–—./|]*\s*", re.I)
PRIVATE = re.compile(r"(?i)\b(?:password|passphrase|credential|credentials|secret|secrets|"
                     r"private.key|access.token|api.key|contact.me|phone.number|my.email)\b|"
                     r"@|://|(?:\d[. ()-]*){8,}|\b(?:[a-f0-9]{12,}|[a-zA-Z0-9_-]{35,})\b")
# Punctuation, numbers, opaque paths and issue links are not model inputs.
LINK = re.compile(r"(?i)\S*(?:[/\\]|#\d|www\.)\S*")
W = re.compile(r"[A-Za-z]{2,32}")


def normalize(title):
    if not title or not title.isascii() and not re.search(r"[a-zA-Z]", title):
        return None
    if PRIVATE.search(title):
        return None
    text = title.strip()
    while True:
        previous = text
        text = TAG.sub("", text).lstrip(" *#_:;.,!~\u2013\u2014-")
        if previous == text:
            break
    text = LINK.sub(" ", text)
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    words = W.findall(text.lower())
    while words and words[0] in {"bug", "fix", "fixes", "feat", "feature", "features", "enh",
                                 "enhancement", "documentation", "docs", "doc", "test",
                                 "testing", "tests", "tst", "report", "request", "rfe"}:
        words.pop(0)
    if not 2 <= len(words) <= 24:
        return None
    return words


def issue_label(labels):
    observed = {s.strip().lower() for s in labels}
    hit = [k for k, names in LABELS.items() if observed.intersection(names)]
    return hit[0] if len(hit) == 1 else None
