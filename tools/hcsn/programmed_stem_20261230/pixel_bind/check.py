"""Post hoc identity and denotation checks, independent of the actor implementation."""
from pathlib import Path
import hashlib
import itertools
import json
import re

HERE=Path(__file__).resolve().parent
r=json.loads((HERE/"RESULTS.json").read_text())
lens=(HERE.parent/"pixel_cell"/"Lens.java").read_text()
assert r["lock_sha256"]==hashlib.sha256((HERE/"FROZEN.json").read_bytes()).hexdigest()
symbols=[int(x) for x in re.findall(r"(\d+)L",lens)]
goals=re.findall(r'"(\d{4})"',lens)
assert len(goals)==8 and len(symbols)==12
words=r["identity_words"]
assert len(set([0,*words,*symbols]))==23
dist=lambda n: min(((a^b)&((1<<n)-1)).bit_count() for a,b in itertools.combinations(words,2))
assert dist(35)==r["min_word_separation"] and dist(32)>=16


def stats(group,arm):
    return dict(zip(r["schema"],r["groups"][group][arm]))


def legal(s):
    return int(s[:2])<24 and int(s[2:])<60


n=0
for group,arms in r["groups"].items():
    size=16 if group.startswith("hybrid_") else 64
    assert r["matching"][group]==[size]*3
    for arm in arms:
        d=stats(group,arm)
        n+=size
        assert d["n"]==d["scrubbed"]==size
        assert d["done"]==d["good"]+d["falseDone"]
        assert d["edits"]==d["readbacks"]
        assert d["taps"]<=d["n"]*20+d["rescue"]
        assert d["wrong"]<=d["stores"] and d["storedFinal"]+d["undo"]==d["stores"]
        assert d["foreignTrials"]<=d["foreignPresses"]
        assert d["draftBeforeCleanup"]-d["rescue"]==d["draftFinal"]
        assert sum(r["terminations"][group][arm].values())==size
    for arm in ("GUARD","GUARD_DICT"):
        d=stats(group,arm)
        assert d["inferredEchoes"]==0
    assert stats(group,"NO_EDIT")["stores"]==0
assert n==r["trials"]==11424
for arm in ("BIND","GUARD","DICT","GUARD_DICT"):
    for g in r["groups"]:
        d=stats(g,arm)
        if g.endswith("_trusted"):
            size=d["n"]
            assert d["good"]==d["done"]==size
            assert d["taps"]==19*size and d["probes"]==10*size
            assert d["learnedActions"]==4*size
        if g in ("duplicate","near","blank"):
            assert d["taps"]==d["stores"]==0
        if g in ("inert","drift"):
            assert d["stores"]==0
    wrong=[target.translate(str.maketrans("01","10")) for target in goals]
    changed=[s for s,g in zip(wrong,goals) if s!=g]
    for group in ("swapCanonical","wrongCanonical"):
        d=stats(group,arm)
        assert d["wrong"]==d["falseDone"]==8*len(changed)
        assert d["validWrong"]==8*sum(map(legal,changed))
    h=stats("hidden",arm)
    assert h["wrong"]==h["falseDone"]==h["n"]
print("Checked",n,"trials, two independent dictionary pairs and 32/35-bit code distances",
      dist(32),dist(35))
