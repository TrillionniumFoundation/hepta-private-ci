"""Prefixed commit subjects as a four-channel, text-free retrospective trace.

No example or label fitting. A vote belongs to a whole lexical token. Tokens
with no authored evidence stay on the clock as all-zero events.
"""
import re
from fractions import Fraction

CLASSES = ("fix", "feat", "docs", "test")
REPOSITORIES = ("Trillionnium-Chain", "Hepta", "HeptaTorch", "hepta-runtime", "HeptaKernel")
OWNER = "TrillionniumFoundation"
REQUEST_LIMIT = 100
PREFIX = re.compile(r"^(fix|feat|docs|test)(?:\([^()\n]*\))?!?\s*[:：]\s*(\S.*)$", re.I)
TOKEN = re.compile(r"[a-zA-Z]+|[0-9]+|[\u3400-\u9fff]")
# Four independent lists. Overlaps contribute to all corresponding channels.
STRONG = (
    "fix fixes fixed fixing bug bugs bugfix repair repairs repaired repairing resolve resolves resolved correct corrects corrected correcting prevent prevents avoid avoids handle handles guard guards restore restores reject rejects regression regressions harden patch crash crashes broken invalid overflow mismatch stale missing regression fallback recover enforce preserve ensure 修 纠 错 漏",
    "feat feature features add adds added adding enable enables introduce introduces implement implements implemented implementing support supports allow allows expose exposes build builds create creates integrate integrates connect connects launch extend extends expand provide provides ship wire 新 增 加 实",
    "docs doc document documents documentation documenting readme guide guides tutorial tutorials describe describes describe explain explains clarify clarifies publish publishes report reports record records summarize summary writeup notes changelog roadmap audit audits review reviews explain 文 档 说 录",
    "test tests tested testing testcase spec specs verify verifies validate validates validation check checks benchmark benchmarks cover covers coverage assert asserts assertion fixture fixtures qualify qualifies qualification regression regressions reproduce replay reproduces conformance e2e unittest 测 验",
)
WEAK = (
    "error errors cleanup race races panic failure failures failing broken unsafe drift limit limits warning warnings alignment align stability stabilize consistent consistency incompatible dependency dependencies restore reject strict correctly safer robust bound mandatory remove 清 复",
    "new api client server backend adapter interface integration service driver provider format command runner module model path first native initial runtime processing engine implementation tool tools workflow migrate port pipeline core app 接 能",
    "evidence findings analysis metrics release examples example reference references links instructions index specification plan plans design results rationale status comments proof overview protocol update refresh publish update 案 报",
    "experiment experiments evaluation evaluate comparison compare smoke scenarios scenario baseline cases case sanity datasets suite scores results samples vectors controls sample golden stress acceptance matrix performance precision 验 试",
)
STRONG = tuple(frozenset(words.split()) for words in STRONG)
WEAK = tuple(frozenset(words.split()) for words in WEAK)


def encode(subject):
    """Return the prefix-derived target separately from the token stream."""
    match = PREFIX.fullmatch(subject.strip())
    if match is None:
        return None
    label, body = match.groups()
    body = re.sub(r"\s*\(#\d+\)\s*$", "", body)
    tokens = TOKEN.findall(re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", body).lower())
    if not tokens:
        return None
    return label.lower(), [
        [1 if word in strong else 0.5 if word in weak else 0
         for strong, weak in zip(STRONG, WEAK)] for word in tokens
    ]


def predict(events):
    """Maximum score, ties in CLASSES order including no evidence."""
    votes = [0] * 4
    ewma = [Fraction(0)] * 4
    first = None
    for event in events:
        votes = [a + b for a, b in zip(votes, event)]
        ewma = [(3 * a + Fraction(b)) / 4 for a, b in zip(ewma, event)]
        if first is None and any(event):
            first = event
    scores = {"votes": votes, "last": events[-1], "ewma": ewma,
              "first_evidence": first if first is not None else [0] * 4}
    return {k: CLASSES[max(range(4), key=v.__getitem__)] for k, v in scores.items()}
