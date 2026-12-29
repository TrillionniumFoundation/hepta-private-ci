"""Report every changed leaf family, including oracle values and derivatives."""
from collections import defaultdict
import math
from pathlib import Path
import sys

from range_review import check, digest, read


def differences(a,b):
    stats = defaultdict(list)

    def compare(x,y,key):
        check(type(x) is type(y),"type "+key)
        if isinstance(x,dict):
            check(x.keys()==y.keys(),"keys")
            for k in sorted(x):
                compare(x[k],y[k],key+"."+k)
        elif isinstance(x,list):
            for left,right in zip(x,y,strict=True):
                compare(left,right,key+"[]")
        elif type(x) is float:
            check(math.isfinite(x) and math.isfinite(y),"not finite")
            if x.hex()!=y.hex():
                stats[key].append(abs(x-y))
        else:
            check(x==y,"discrete "+key)

    for key in ("base_results","derivative_results"):
        compare(a[key],b[key],key)
    return {k:{"values_changed":len(v),"max_abs":max(v)} for k,v in stats.items()}


if __name__=="__main__":
    a,b = map(Path,sys.argv[1:])
    for f in (a,b):
        print(digest(f/"RUST_OUTPUT.tsv"))
    print(differences(read(a/"QUALIFICATION.json"),read(b/"QUALIFICATION.json")))
