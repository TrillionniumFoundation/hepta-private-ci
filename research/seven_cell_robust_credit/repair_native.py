"""Minimal whole-example correction, exhaustive tests in the finite per-tool domain."""
from itertools import product
import json
import os
from pathlib import Path
import sys
from quarter_bare import mapped
from sense_prepare import HERE,check,digest,dump,pin

PLAN = "3a8ce6bdf7a43ef5173aa0022a2729d0de704a02c7e151c875b8481aea974529"
LOCK = "520d453dbec8d91d775ce067d0cbafba3f851a2ae585fd27db91e94b89ae4e8d"
BAD = 2**64-1


class Repair:
    def __init__(self,folder):
        self.owned = []
        check(digest(HERE/"REPAIR_PLAN.md")==PLAN,"registered plan")
        try:
            self.project = mapped(folder,LOCK,"repair",self.owned)["repair_project"]
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.owned:
            os.close(self.owned.pop())


def test(folder):
    api = Repair(folder)
    try:
        invalid = [(18,5,0),(0,17,1),(17,1,2),(BAD,1,0),(1,BAD,0),(11,13,BAD)]
        for x in invalid:
            check(api.project(*x)==BAD,"invalid")
        vals = []
        comparisons = pairs = triples = 0
        states = list(product(range(17),(0,1)))
        boxes = {(v,b):{t for t in range(18) if int(v>=t)==b} for v,b in states}
        project = {}
        for t,(v,b) in product(range(18),states):
            out = api.project(t,v,b)
            ok = boxes[v,b]
            check(out==min(ok,key=lambda j:abs(t-j)),"unique closest")
            project[t,v,b] = out
            vals.append(out)
            for y in ok:
                for x in range(17):
                    check((x>=t)==(x>=out) or (x>=t)!=(x>=y),"inclusion")
                    comparisons += 1
            for other in boxes.values():
                if t in other:
                    check((out in other)==bool(ok&other),"all compatible peers retained")
                    pairs += 1
        for t,a,b in product(range(18),states,states):
            wanted = boxes[a]&boxes[b]
            if wanted:
                first = project[project[t,*a],*b]
                second = project[project[t,*b],*a]
                check(first==second==min(wanted,key=lambda y:abs(t-y)),"commuting updates")
                triples += 1
        return dict(code={k:digest(HERE/k) for k in ("repair_cells.hepta","repair_kernel.json",
                    "repair_native.py")},plan=PLAN,invalid=len(invalid),states=len(vals),out=pin(dump(vals)),
                    inclusion=comparisons,preserved=pairs,commuting=triples)
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1])),sort_keys=True,indent=2))
