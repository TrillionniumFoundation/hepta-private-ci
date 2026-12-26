"""Separate actor and metered C service. The actor never receives the current value."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from cache_actor import ARMS,act
from cache_service import CURRENT,prepare,refresh
from cache_tasks import HERE,Task,encoded,ref,require
from quarter_bare import mapped
from sensor_owner import GATE,plan
from sensor_routes import LOCK,MODES,assign

PROBES = "1031dd40d5c0742bca546b33391af0c16e66d2131bdad3508b8cfce22bda097a"


def actor(sensor):
    table = plan()
    raw = (HERE/"sensor_probes.json").read_bytes()
    require(sha256(raw).hexdigest()==PROBES,"crossed probes")
    spec = json.loads(raw)
    require(spec["plan"]==GATE,"same plan")
    fds = []
    try:
        fn = mapped(sensor,LOCK,"sensor",fds)["sensor_bit"]
        for line in sys.stdin.buffer:
            i,x,h = json.loads(line)
            slots = {m:assign(m,table[m]["cuts"],i,x,fn) for m in MODES}
            out = {}
            for name,row in spec["sets"].items():
                a = act(table[name]["cells"],slots[name],x)
                out[name] = [a,int(x>row["pooled"]),{m:row["configs"][m]["mask"][j]
                                                      for m,j in slots.items()}]
            sys.stdout.buffer.write(encoded([h,slots,out]))
            sys.stdout.buffer.flush()
    finally:
        while fds:
            os.close(fds.pop())


def execute(folder,dst,sensor):
    billed = Counter()
    n = 0
    with (folder/"observations").open("rb") as obs,(folder/"current").open("rb") as data,\
         dst.open("xb") as trace,subprocess.Popen(
             [sys.executable,"-B","-S",str(HERE/"sensor_service.py"),sensor],
             cwd=HERE,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as peer:
        try:
            for index,line in enumerate(obs):
                i,stamp,x = json.loads(line)
                ident = ref(Task(stamp,x,None))
                peer.stdin.write(encoded([i,x,ident]))
                peer.stdin.flush()
                key,slots,actions = json.loads(peer.stdout.readline())
                require(ident==key and slots["clock"]==i and set(actions)==set(slots)==set(MODES),"actor")
                def pay(label,flag):
                    require(type(flag) is int and flag in (0,1),"action")
                    billed[label] += flag
                    return refresh(data.fileno(),index) if flag else None
                replies = {}
                for m,(a,b,configs) in actions.items():
                    require(set(configs)==set(MODES) and configs[m]==a[ARMS.index("loss")],"crossing")
                    rows = {k:pay(m+"."+k,v) for k,v in zip(ARMS,a,strict=True)}
                    rows["pooled"] = pay(m+".pooled",b)
                    for route,v in configs.items():
                        if route!=m:
                            rows[route] = pay(m+"."+route,v)
                    replies[m] = rows
                trace.write(encoded([ident,slots,replies]))
                n += 1
        finally:
            peer.stdin.close()
        require(not peer.stdout.read() and peer.wait()==0,"actor exit")
        require(os.fstat(data.fileno()).st_size==CURRENT.size*n,"data")
    return dict(plan=GATE,probes=PROBES,billing=billed,tasks=n,total=sum(billed.values()),
                bytes=sum(billed.values())*CURRENT.size,trace=sha256(dst.read_bytes()).hexdigest())


def run(src,sensor,folder):
    prepare(src,folder)
    first = execute(folder,folder/"first",sensor)
    second = execute(folder,folder/"cold",sensor)
    require(first==second and (folder/"first").read_bytes()==(folder/"cold").read_bytes(),"cold replay")
    return dict(one=first,cold_equal=True)


if __name__=="__main__":
    os.umask(0o077)
    if len(sys.argv)==2:
        actor(Path(sys.argv[1]))
    else:
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
