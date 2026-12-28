"""Compare the compiled order threshold with discrete convex minimization."""
from pathlib import Path
from itertools import product
from hashlib import sha256
from lineage_source import check,digest,wire
from lineage_arithmetic import sealed_load
from reg111_project import Q,run
import json,sys


def native(folder):
    handles=[]
    raw=(folder/"manifest.json").read_bytes()
    check(raw==Path("reg111_native.json").read_bytes())
    check(sha256(raw).hexdigest()=="f694ee90826bc5831cc73401293ad2ea1117ecdfbf0c13b9f8ef5139a1e141a1")
    item=json.loads(raw)["artifacts"]["actionlevel"]
    check(sha256(Path("actionlevel.hepta").read_bytes()).hexdigest()==item["source_sha256"])
    fn=sealed_load(folder/"actionlevel.so",item,handles,{"actionlevel":5})["actionlevel"]
    good=bad=0
    invalid=(1<<64)-1
    for key in (0,1,2,2*Q-1,2*Q,2*Q+1,2*Q+2,invalid):
        for ordered in product([0,1,Q-1,Q,Q+1,Q+2,invalid],repeat=4):
            result=fn(key,*ordered)
            if key>2*Q+1 or max(ordered)>Q+1 or list(ordered)!=sorted(ordered,reverse=True):
                check(result==invalid)
                bad+=1
            else:
                def slope(t):
                    return 2*(t-key//2)+1-sum(max(0,2*(x-t)-1) for x in ordered)
                check(key%2<=result<=Q)
                check((result==key%2 or slope(result-1)<0) and (result==Q or slope(result)>=0))
                good+=1
    count=0
    def measured(*args):
        nonlocal count
        count+=1
        return fn(*args)
    report=run(measured)
    check(digest(report)=="0d2d8b5fc526e843f5d7da86809e5c0a133f7ea02ffac560bc0deb969e30302b")
    return dict(valid=good,invalid=bad,replay=count,confirmed=digest(report))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(native(Path(sys.argv[1]))))
