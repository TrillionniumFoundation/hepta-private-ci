"""Select a monotone subset of enabling events while keeping hard exclusions fixed."""
from pathlib import Path
import json,sys,itertools,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import scope_role as role
from hia_action import choose

WRITEABLE=("write","read","specific_read","amend","enact","request","accept")
IDS=[role.KEYS.index(k) for k in WRITEABLE]
BASE=role.ALL-sum(1<<i for i in IDS)
PINS={"turn_probe_blind.jsonl":"5cc5a7c3e76108cc3efd5f71d4ad01f92e089a88692cf8e0ebfb49edbffd759e",
      "turn_late_blind.jsonl":"4716fc4968c535ba00aa6eaa119e212cd135c4b2f841bd043ee96f5b2d067057"}


def require(condition,why):
    if not condition:
        raise ValueError(why)


def load():
    output=[]
    for name,pin in PINS.items():
        raw=(HERE/name).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==pin,"only past feedback")
        output.extend(list(map(json.loads,raw.splitlines())))
    require(len(output)==102,"feedback size")
    return output


def outcomes(data,mask,mode="python"):
    require(role.extract(role.table(mask))==mask,"invalid field")
    exact=correct=wrong=outsider=0
    for i,r in enumerate(data):
        y=r["expected"]
        p=role.run(r["history"],r["utterance"],mask,mode)
        bit=1<<i
        if p==y:
            exact|=bit
        if p["commit"]:
            if p==y:correct|=bit
            else:wrong|=bit
        if y["intent"] is None and p["intent"] is not None:
            outsider|=bit
    return exact,correct,wrong,outsider


def summary(a):
    return [[((v&((1<<30)-1)) if k==0 else v>>30).bit_count() for v in a] for k in range(2)]


def gain(a,b):
    if any(old&~new for old,new in zip(a[:2],b[:2])) or any(new&~old for old,new in zip(a[2:],b[2:])):
        return None
    return sum((x^y).bit_count()*w for x,y,w in zip(a,b,(1,2,2,1)))


def solve():
    rows=load()
    stats={}
    for bits in itertools.product((0,1),repeat=len(IDS)):
        mask=BASE+sum(v<<i for v,i in zip(bits,IDS))
        stats[mask]=outcomes(rows,mask)
    mask=BASE
    path=[]
    while True:
        options=[]
        for i in IDS:
            nxt=mask|1<<i
            g=gain(stats[mask],stats[nxt])
            if g:
                options.append((g,i,nxt))
        if not options:
            break
        candidates=[[g,len(role.EXTRA)-i] for g,i,_ in options]
        j,z=choose(candidates,[len(role.EXTRA)+1,1],1,1)
        require(j>=0 and z[j]==max(z),"ranking")
        g,i,nxt=options[j]
        path.append(dict(start=mask,index=i,name=role.KEYS[i],gain=g,after=nxt,summary=summary(stats[nxt])))
        mask=nxt
    allowed=[m for m in stats if gain(stats[BASE],stats[m]) is not None]
    best=max(gain(stats[BASE],stats[m]) for m in allowed)
    optimum=[m for m in allowed if gain(stats[BASE],stats[m])==best]
    # Primary model follows the actual one-step sequence, even if a joint edit is better.
    for m in {BASE,mask,role.ALL}:
        require(outcomes(rows,m,"vm")==stats[m],"V9 drift")
    return dict(fixed=BASE,available=WRITEABLE,initial=summary(stats[BASE]),states=len(stats),
        allowed=len(allowed),joint_best=best,optimal=len(optimum),joint_min_size=min(m.bit_count() for m in optimum),
        greedy_gain=gain(stats[BASE],stats[mask]),edits=path,primary=mask,summary=summary(stats[mask]),
        full=summary(stats[role.ALL]),sweep_sha256=hashlib.sha256(json.dumps(stats,sort_keys=True).encode()).hexdigest(),
        production=False,device_actions=0)


if __name__=="__main__":
    print(json.dumps(solve(),sort_keys=True))
