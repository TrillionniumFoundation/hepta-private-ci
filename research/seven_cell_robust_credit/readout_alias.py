"""Keep the first occurrence within each frequency. The original panel remains primary."""
from pathlib import Path
import json
import sys

from outside_fit import HERE,SPECS,TRAIN,table,hash_file,check
from outside_score import TEST,ratios


def sensitivity(train,test,detail):
    primary=json.loads((HERE/"outside_score.json").read_bytes())
    check(hash_file(detail)==primary["details"],"scores")
    rows=json.loads(detail.read_bytes())
    kinds=("complete","training_A","target_C")
    retained={k:{} for k in kinds}
    removed={k:[] for k in kinds}
    for g,(_,_,horizon) in SPECS.items():
        a=table(train/(g+".csv"),g,TRAIN[g],80)
        b=table(test/(g+".csv"),g,TEST[g],horizon)
        for name,values in a.items():
            for key,prefix in zip(kinds,(values+b[name],values[16:48],b[name]),strict=True):
                first=retained[key].setdefault((g,tuple(prefix)),name)
                if first!=name:
                    removed[key].append([name,first])
    out={}
    for k,subset in retained.items():
        sample=[rows[name] for name in subset.values()]
        losses=list(map(ratios,sample))
        bank=sum(r["bank"] for r in losses)
        candidate=sum(r["policy"] for r in losses)
        out[k]=dict(removed=removed[k],remaining=len(sample),updated=sum(r["adopt"] for r in sample),
                    wins=sum(r["policy"]<r["bank"] for r in losses),losses=sum(r["policy"]>r["bank"] for r in losses),
                    relative=float((candidate-bank)/bank),one_percent=candidate*100<=99*bank)
    return out


if __name__=="__main__":
    print(json.dumps(sensitivity(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
