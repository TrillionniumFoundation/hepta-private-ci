"""Every scalar projection is a unique nearest feasible threshold. Compare archived paths as controls."""
from itertools import product
import json
from pathlib import Path
import sys

from project_fit import BAD,HERE,Joint,Projector,SEEDS,check,digest,verify_gepa


def test(m):
    count = ranks = 0
    for p,v,y in product(range(18),range(17),(0,1)):
        q = m.bit(p,v,y)
        legal = [z for z in range(18) if int(v>=z)==y]
        check(q in legal and all(abs(p-q)<abs(p-z) for z in legal if z!=q),"nearest")
        count += 1
    for diff,good,bad,mode in product(range(-128,129),(0,1,16384),(0,1,16384),(False,True)):
        m.priority(diff,good,bad,mode)
        ranks += 1
    invalid = (m.bit(18,0,0),m.bit(1,17,0),m.bit(3,4,2),m.key(257,0,0,0),
               m.key(128,16385,0,0),m.key(128,0,16385,1),m.key(10,0,0,2))
    check(all(v==BAD for v in invalid),"invalid")
    return dict(projections=count,ranks=ranks,rejected=len(invalid))


def run(root,build,source):
    framework,n = verify_gepa(root)
    check(digest(source)==json.loads((HERE/"gepa_input_A.json").read_bytes())["packet"],"old source")
    data = json.loads(source.read_bytes())["groups"]
    previous = json.loads((HERE/"gepa_A.json").read_bytes())["results"]
    machine = Projector(build)
    try:
        result = test(machine)
        checked = 0
        for name,rows in data.items():
            for method,mode in (("current_best","S"),("pareto","P")):
                for seed in SEEDS:
                    run = Joint(rows,seed,machine,framework,mode).optimize()
                    old = previous[name][method][seed]
                    check(all(old[k]==run[k] for k in ("stream","rule","train")),"same search")
                    checked += 1
        toy = [[[i%17],int(i>=8),0] for i in range(17)]
        v = Joint(toy,0,machine,framework,"JE").optimize()
        check(v["cost"]["predictions"]==18*len(toy),"one threshold")
        return dict(result,modules=n,verified=checked,single=v["stream"])
    finally:
        machine.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
