"""Preserve coverage and reconstruction while testing a mismatched native action."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from cache_review import HERE,TEST,reconstruct,require
from host_selection import extract

DISAGREEMENT = ("codex-hepta-agentd::learning_runtime learning_fit::panel::"
                "signed_next_use_of_another_action_keeps_the_journal_pending")


def single(path):
    lines = path.read_text().splitlines()
    reports = [s for s in lines if s.strip().startswith("Summary [")]
    require(len(reports)==1 and reports[0].endswith("1 test run: 1 passed, 22 skipped"),"focus")
    cases = [s.split(") ",1)[-1] for s in lines if re.match(r"^\s*PASS\s+\[",s)]
    require(cases==[TEST],"fixture")


def names(values):
    return sha256(("\n".join(sorted(values))+"\n").encode()).hexdigest()


def check(archive,owner,focus,full):
    require(owner.read_bytes()==(HERE/"cache_owner.json").read_bytes(),"physical trace")
    transcript = reconstruct(archive)["transcript"]
    single(focus)
    normal = set(extract(full,407,0,13))
    require(DISAGREEMENT in normal and TEST not in normal,"case coverage")
    before = json.loads((HERE/"cache_review.json").read_bytes())
    require(names(normal-{DISAGREEMENT})==before["names"],"prior coverage")
    return dict(prior=before["names"],names=names(normal),passed=len(normal),skipped=13,
                added=DISAGREEMENT,external=TEST,external_passed=1,transcript=transcript)


if __name__=="__main__":
    print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
