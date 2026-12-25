"""Follow up the observed four/six gap. Keep earlier endpoints fixed."""
import json
import sys
from pathlib import Path
import lag_budget
from replay import HERE,read,same,digest


def main(paths):
    lag_budget.K=(1,2,3,4,5,6,8,"T")
    report=json.loads(json.dumps(lag_budget.run(*paths)))
    previous=read("lag_budget.json")
    improved=0
    for k,v in previous["sources"].items():
        for q,p in v["intervals"].items():
            new=report["sources"][k]["intervals"][q]
            same(new["low"],p["low"],"same relaxation")
            same((new["endpoint"],new["strong"]),(p["endpoint"],p["strong"]),"same status")
            if new["high"]>p["high"]:
                raise ValueError("previous feasible set")
            improved+=int(new["high"]<p["high"])
    return dict(wins={k:report[k]["5"] for k in ("endpoint","strong")},
                data={k:v["intervals"]["5"] for k,v in report["sources"].items()},
                additional_upper_improvements=improved,pin=digest(HERE/"lag_budget.json"))


if __name__=="__main__":
    print(json.dumps(main([Path(p).resolve() for p in sys.argv[1:]]),sort_keys=True,indent=2))
