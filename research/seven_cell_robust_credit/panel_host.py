"""Validate the ordered panel's five nextest cases in both host runs."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from host_selection import SUITE,extract,require

CASES = [
    "unanimous_panel_qualifies_and_recovers_candidate",
    "single_margin_keeps_parent_despite_winning_the_first_pair",
    "losing_panel_retains_parent_after_initial_win",
    "tied_panel_retains_parent_after_initial_wins",
]
ASSIGNMENT = "plan_binds_every_pair_and_task_in_order"
SOURCES = [
    "src/learning_heads.rs","src/learning_pair.rs","src/learning_panel.rs",
    "src/learning_terminal.rs","src/lib.rs","tests/support/learning_fit.rs",
    "tests/support/learning_fit_setup.rs","tests/support/learning_panel.rs",
]


def audit(agent,margin,focus,full):
    prefix = SUITE+"::learning_runtime learning_fit::panel::"
    selected = extract(focus,5,0,16)
    complete = extract(full,406,0,12)
    names = {prefix+name for name in CASES+[ASSIGNMENT]}
    require(set(selected)==names=={n for n in complete if n.startswith(prefix)})
    data = json.loads(margin.read_bytes())
    rows = data["planned"]
    require([(x["n"],x["margin"]) for x in rows]==[(3,3),(3,1),(3,-1),(4,0)])
    require([x["decision"] for x in rows]==["Qualified"]+["NoUpdate"]*3)
    cases = {key:row for key,row in zip(CASES,rows,strict=True)}
    return dict(paths=cases,plan=ASSIGNMENT,
                tests=[dict(passed=len(s),skipped=num,
                            names=sha256(("\n".join(sorted(s))+"\n").encode()).hexdigest())
                       for s,num in [(selected,16),(complete,12)]],
                checked_files={k:sha256((agent/k).read_bytes()).hexdigest() for k in SOURCES},
                margin_file=sha256(margin.read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
