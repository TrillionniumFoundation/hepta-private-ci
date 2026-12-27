"""Reconstruct previously accepted training steps and freeze desk decisions."""
from bisect import bisect_left,bisect_right
from hashlib import sha1
from itertools import product,permutations
import json
from pathlib import Path
import subprocess as sp
import sys
from .wide_archive import read,ROOT,digest
from .identify_fit import fit
from .wide_peer import need
from .desk_cross import route,prototypes,connect,terms,choose,step,TOOLS

REV = "90e58e8679d8ec52a326040b6cddcd1da50a2cad"
PINS = {
    "words":"fbe1afb792322574a9269412dbd40784d097a193",
    "adjusted":"02c67a84ff0fadaf59ee09bd3ac59abef77e957e",
    "s":"55ef03aab7e476a017392477d23a497fe08cfca5",
    "q":"5d146d9dd6b0cfa35c7f69ca19f0138ccb2ca325",
    "m":"5f914ef792fc8d5b5d09a2e3f3bcd38b64747654",
    "rank_policies":"e8fed6b9368d9a462af3714eb7fc248d04049406",
    "rank_counts":"e465096e50e7dcaf31d0225b889132f2db5c78e7",
}
HERE = Path(__file__).resolve().parent
INDEX = [(f,c,i,j) for f in range(12) for c in range(2) for i,j in permutations(range(5),2)]
LOOKUP = {v:i for i,v in enumerate(INDEX)}


def read_desk(trees,objects):
    d = {}
    for label,k in PINS.items():
        name = ROOT+"desk_"+label+".json"
        key = sp.check_output(["git","--no-lazy-fetch","-C",trees,"rev-parse",REV+":"+name]).strip()
        need(key.decode()==k,"snapshot")
        raw = sp.check_output(["git","--no-lazy-fetch","-C",objects,"cat-file","blob",k])
        need(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==k,"blob")
        d[label] = json.loads(raw)
    return d


def episodes(panel):
    need(panel in ("train","length","novel"),"split")
    short = panel=="train"
    for length in ((1,2) if short else (3,4)):
        for order in permutations(range(4),length):
            for off in (range(4) if short else (None,)):
                for color,f in product(range(2),range(6,12) if panel=="novel" else range(6)):
                    offset = off if short else f%4
                    path = []
                    for i,a in enumerate(order+(4,)):
                        c = color^(i%2)
                        decoy = (a+1+(i+offset)%4)%5
                        left,right = (decoy,a) if c else (a,decoy)
                        path.append((LOOKUP[f,c,left,right],a))
                    yield f%6,path


def accepted(data,cards):
    plans = {}
    masks = [0]*768
    train = [p for f,p in episodes("train")]
    saved = data["adjusted"]["results"]["rank"]
    for t,key in enumerate("sqm"):
        margins = data[key]["values"][:240]
        cols = [sorted(c) for c in zip(*margins,strict=True)]
        policy = []
        for row in margins:
            ranks = [bisect_left(col,v)+bisect_right(col,v) for col,v in zip(cols,row,strict=True)]
            policy.append(ranks.index(max(ranks)))
        wins = [all(policy[i]==a for i,a in path) for path in train]
        need("".join(str(int(b)) for b in wins)==saved["reports"][key]["train"]["wins"],"success")
        for j,b in enumerate(wins):
            if b:
                path = [(cards[i],policy[i]) for i,a in train[j]]
                need(path==plans.setdefault(j,path),"teacher agreement")
                masks[j] |= 1<<t
    need([sum(bool(m&k) for m in masks) for k in range(8)]==saved["coverage"]["train"]["union"],"joint")
    return [[plans[j] for j,m in enumerate(masks) if m&k] for k in range(8)]


def source_banks(archive,fixture):
    learned,report,order = fit(archive,fixture)
    need(report==json.loads((HERE/"identify_lock.json").read_bytes()),"prior")
    texts = [frame.format(join.join(words[j] for j in v))
             for _,frame,join,words in archive["three_words.json"]["train"]
             for n in (1,2) for v in permutations(range(4),n)]
    return [prototypes([texts[i] for i in order],learned["both"+str(k)][0]) for k in range(8)]


def freeze(archive,fixture,data):
    words = [r[1:] for r in data["words"]]
    cards = [(c,words[f][i],words[f][j]) for f,c,i,j in INDEX]
    need(len(set(cards))==480,"cards")
    desk = [route(log) for log in accepted(data,cards)]
    other = source_banks(archive,fixture)
    tables,locks = {},{}
    def lock(k,w,bank):
        # Each outcome is evaluated pointwise. No other card enters the model.
        actions = "".join(str(step(card,w,bank)) for card in cards)
        need(k not in tables,"duplicate")
        tables[k] = actions
        locks[k] = dict(decisions=digest(actions),wire=w,terms=len(bank),bank=digest(bank))
    for i,(w,local,report) in enumerate(desk):
        for j,(remote,n) in enumerate(other):
            lock(f"set-{i}{j}",w,connect(local,remote))
    w,local,_ = desk[7]
    remote,_ = other[7]
    lock("other-only",w,connect({},remote))
    lock("reverse",tuple(1-k for k in w),connect(local,remote))
    for variant in ("word","joint"):
        lock(variant,w,connect(local,remote,mode=variant))
    for perm in permutations(TOOLS):
        lock("perm-"+"".join(map(str,perm)),w,connect(local,remote,perm=perm))
    need(tables["perm-0123"]==tables["set-77"] and len(locks)==92,"variants")
    info = []
    for _,_,report in desk:
        h = report.pop("history")
        info.append(dict(report,history=digest(h),switches=sum(a!=b for a,b in zip(h,h[1:]))))
    out = dict(revision=REV,desk=info,paired=[(n,len(d)) for d,n in other],locks=locks)
    return tables,json.loads(json.dumps(out))


def collect(h1,b,fixture,h2,obj):
    return read(h1,b),json.loads(Path(fixture).read_bytes()),read_desk(h2,obj)


if __name__=="__main__":
    _,info = freeze(*collect(*sys.argv[1:]))
    print(json.dumps(info,indent=2,sort_keys=True))
