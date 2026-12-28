"""Group-level sensitivity under the original frozen private assessment only."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from .. import screen
from . import aggregate,group_bounds as bounds
from .aggregate import digest,require,HERE


GROUP_PLAN = "fc3660521bd15eef54721678fb656d16cd131f6b"
SCREEN = "88f4ba46ed52d7f082b0ff368243b7d70a24a45c"
PINS = {
    "GROUP_PLAN.md":"356096de1f99a4eb748dbc7bd5efe919b9358b9cb5969f4f8799f34a1326aa43",
    "../screen.py":"df53fd350be57a8174808674687a37a26b7a4203ff342b19d660ed35e280290e",
    "../screen.json":"e4280f3b2333b34665f655a978f8dfe5ee7ecf2a76e50b229c4e707da07153b3",
    "../SCREEN_PLAN.md":"24c736399463719c74acf9b8e338e8518793a77bfa227a698d39f5136df254d6",
    "../model.py":"09085bfab17323444ffaf3320909aab3b64dc8715e3082a7fa73c6abbfca7c01",
    "../../score.py":"09a26ed04e9d961ccf79e79d56913c0473442f1f62cf6cbf1203921662266066",
    "../../arguments/values.py":"91e7cb8e7ec2036d30970398bdc9502b9324df0a8d57635153eed96a35554f22",
}


def locks():
    aggregate.frozen()
    require(all(digest(HERE/k)==v for k,v in PINS.items()),"changed screen")
    return {**PINS,**{n:digest(HERE/n) for n in ("aggregate.py","group_bounds.py","group_run.py")}}


def capture(take,y,g,actual,eligible):
    require(len(take)==len(y)==len(g) and len(eligible)==len(actual),"row alignment")
    counts = [[0,0,0,int(n)] for n in actual]
    for i in range(len(take)):
        if take[i]:
            j = int(g[i])
            require(0<=j<len(actual) and eligible[j],"misassigned proposal")
            counts[j][0] += 1
            counts[j][1] += int(y[i,0])
            counts[j][2] += int(y[i,1])
    rows = tuple(tuple(row) for row,ok in zip(counts,eligible,strict=True) if ok)
    bounds.validate(rows)
    return rows


def check_count(rows,answer):
    require(list(map(sum,zip(*rows))) == [answer[k] for k in
            ("proposals","correct","nonempty","actual_nonempty")],"mismatched assessment")
    require(sum(bounds.net(rows)) == answer["net"],"mismatched group score")


def run(repo):
    pins = locks()
    saved = json.loads((HERE.parent/"screen.json").read_bytes())
    original = screen.assess
    gathered = []
    def wrapper(take,y,g,actual,eligible):
        result = original(take,y,g,actual,eligible)
        rows = capture(take,y,g,actual,eligible)
        check_count(rows,result)
        gathered.append((rows,result))
        return result
    with patch.object(screen,"assess",wrapper):
        report = screen.run(repo)
    require(report==saved and pins==locks() and screen.assess is original,
            "frozen outputs not reproduced")
    groups = {}
    for name,(rows,result) in zip(report["policies"],gathered,strict=True):
        require(result == saved["policies"][name]["assessment"] and
                len(rows)==saved["parts"]["assess"]["dialogues"],"misaligned policy")
        groups[name] = rows
    require(set(groups)=={"simple","linear","products"},"missing comparator")
    first,second = groups["products"],groups["linear"]
    require(all(x[-1]==y[-1] for x,y in zip(first,second,strict=True)),"unpaired groups")
    diffs = tuple(a-b for a,b in zip(bounds.net(first),bounds.net(second),strict=True))
    return dict(schema="fixed-group-sensitivity-v1",plan=GROUP_PLAN,source=SCREEN,pins=pins,
                policies={k:bounds.summarize(v) for k,v in groups.items()},
                paired_product_minus_linear=bounds.sensitivity(diffs),
                identical_frozen_summary=True,original_passed=saved["passed"],
                actual_cost=None,actual_effect=None,actual_net=None,independent_new_groups=0,
                authority=False,execution=False,reward=False)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    print(json.dumps(run(parser.parse_args().archive),indent=2,sort_keys=True,allow_nan=False))
