"""Independent check from ordered pairs of continuations, without variance formulas."""
from collections import defaultdict
from contextlib import closing
from fractions import Fraction as F
import json
from pathlib import Path
from statistics import mean
import sys
from tempfile import TemporaryDirectory

from host import Controller
from host.adapter.receiver import Endpoint
from host.native_cell.owner import Native
from stream_owner import require
from ...reader import catalog
from ...support.dataset import Approval, load


def rates(groups):
    totals = defaultdict(lambda:[[0,0,0],[0,0,0]])
    for (_,e),rows in groups.items():
        for i,state,y in zip(rows.task,rows.state,rows.y,strict=True):
            if state in (2,4):
                totals[i][e][0] += 1
                totals[i][e][1] += int(y)
            else:
                totals[i][e][2] += 1
    return [item for item in totals.values() if all(n>=2 and rest>=10 for n,_,rest in item)]


def verify(groups, recorded, k):
    data = rates(groups)
    require(len(data) == recorded["tasks"], "eligible task count")
    for name,(a,b) in dict(even=(0,0),odd=(1,1),cross=(0,1)).items():
        same, different = [],[]
        for i,left in enumerate(data):
            for j,right in enumerate(data):
                m,s,_ = left[a]
                n,t,_ = right[b]
                if i == j and a == b:
                    same.append(F(s*(s-1),m*(m-1)))
                elif i == j:
                    same.append(F(s*t,m*n))
                else:
                    different.append(F(s*t,m*n))
        pair_gap = mean(same)-mean(different)
        actual = pair_gap*k/(k+2)**2
        require(actual == F(recorded["designs"][name]["gain_exact"]), "pair identity")


def audit(worker,archive):
    result = json.loads(Path(__file__).with_name("result.json").read_bytes())
    for domain, panel in result["panels"].items():
        with TemporaryDirectory() as folder, closing(Controller(Path(folder)/domain,domain,create=True)) as host:
            permit = Approval(Native(Endpoint(host,catalog(domain)),worker),width=True,feedback=True)
            _,groups,_,_ = load(archive,domain,"gpt",permit)
            verify(groups,panel,result["budget"])
            permit.check()
            permit.close()


if __name__ == "__main__":
    audit(*sys.argv[1:])
    print("verified")
