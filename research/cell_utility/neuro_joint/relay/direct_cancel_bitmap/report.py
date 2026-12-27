from statistics import mean
import json
from .run import HERE
from .replay import arm_name
from .sketch import SEEDS,TYPES,WIDTHS


def summarize(report):
    for group,d in report["evaluation"]["scores"].items():
        print(group,"dense",d["dense"],"central",d["central"])
        for m in WIDTHS:
            for mode in TYPES:
                entries = [d[arm_name(m,s,mode)] for s in SEEDS]
                net = [v[4]/1e12 for v in entries]
                print(group,m,mode,entries[0][3],mean(v[5] for v in entries),
                      *[round(x,7) for x in (mean(v[1] for v in entries)/1e12,
                        mean(net),min(net),max(net))],sum(v>0 for v in net))


if __name__=="__main__":
    summarize(json.loads((HERE/"results.json").read_bytes()))
