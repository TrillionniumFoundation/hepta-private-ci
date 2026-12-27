"""A separate 4,608-path transfer panel, without learning from its cards."""
from collections import Counter
from functools import lru_cache
from hashlib import sha1,sha256
from itertools import permutations,product
from math import perm
from pathlib import Path
import json
import subprocess as sp
import sys
from .desk_fit import REV,ROOT,INDEX,LOOKUP,freeze,collect,source_banks,accepted,HERE
from .desk_cross import route,connect,step,TOOLS
from .desk_history import play,compare,restrict
from .wide_peer import need
from .wide_archive import digest

L = {"languages":"85c6ebc4007f5e1352e5910428dd20c43565b30a",
     "language_catalog":"d3bb92ec285547d425a3b215bf6bf013cb0468f3"}


def load(trees,obj):
    parts = []
    for k,key in L.items():
        p = ROOT+"desk_"+k+".json"
        need(sp.check_output(["git","--no-lazy-fetch","-C",trees,"rev-parse",REV+":"+p]).strip().decode()==key,
             "version")
        b = sp.check_output(["git","--no-lazy-fetch","-C",obj,"cat-file","blob",key])
        need(sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==key,"file")
        parts.append((json.loads(b),sha256(b).hexdigest()))
    need(parts[0][1]==parts[1][0]["phrases"],"catalog")
    return parts[0][0],parts[1][0]


def turn(f,c,x,s):
    y = (x+1+s)%5
    return LOOKUP[f,c,x,y] if c==0 else LOOKUP[f,c,y,x]


def paths():
    for n in (3,4):
        for order in permutations(TOOLS,n):
            for offset,c,f in product(range(4),range(2),range(12)):
                yield f,[(turn(f,c^(j%2),a,(offset+j)%4),a) for j,a in enumerate(order+(4,))]


def dp(table,f):
    """Count all correctly observed prefixes instead of enumerating permutations."""
    @lru_cache(None)
    def search(c,offset,used):
        n = used.bit_count()
        total = 0
        for target in range(5):
            if used>>target&1 or target==4 and n<3:
                continue
            j = turn(f,c,target,offset)
            if restrict(int(table[j]),used)!=target:
                continue
            total += 1 if target==4 else search(1-c,(offset+1)%4,used|1<<target)
        return total
    return sum(search(c,o,0) for c in (0,1) for o in range(4))


def closed(row):
    fixed = {i for i in TOOLS if i==row[i]}
    f = len(fixed)
    stop = row[4]
    threes = perm(f,3) if stop==4 else (3*perm(f-1,2) if stop in fixed else 0)
    return 8*(threes+perm(f,4))


def audit(a,fixture,data,extra,manifest):
    tables,lock = freeze(a,fixture,data)
    need(lock==json.loads((HERE/"desk_cross_lock.json").read_bytes()),"training lock")
    union = set(v for row in data["words"]+extra for v in row[1:])
    need(len(union)==120,"new phrases")
    def panel(words):
        return [(c,words[f][1+i],words[f][1+j]) for f,c,i,j in INDEX]
    train,queries = panel(data["words"]),panel(extra)
    need(digest([(("green","blue")[c],s,t) for c,s,t in queries])==manifest["observations"],"cards")
    raw = list(paths())
    ix = [tuple(i for i,a in p) for f,p in raw]
    need(len(set(ix))==4608 and digest(ix)==manifest["worlds"],"worlds")
    need(sum(map(len,ix))==manifest["full_turns"]==20736,"turns")
    need(Counter(Counter(p[0] for p in ix).values())=={12:384},"branching")
    batches = [[p for style,p in raw if style==f] for f in range(12)]
    names = [row[0] for row in extra]
    need(len(set(names))==12 and all(len(v)==384 for v in batches),"groups")
    remote = source_banks(a,fixture)
    arms = {}
    compact = {}
    checked = 0
    for i,log in enumerate(accepted(data,train)):
        w,local,meta = route(log)
        for j,(other,_) in enumerate(remote):
            key = f"set-{i}{j}"
            bank = connect(local,other)
            need(digest(bank)==lock["locks"][key]["bank"] and list(w)==lock["locks"][key]["wire"],"bank")
            # No new selected phrase can belong to the local training vocabulary.
            table = [step(card,w,bank) for card in queries]
            groups = {}
            for f,group in enumerate(batches):
                rows = [play(path,table,True) for path in group]
                wins = sum(v for v,c in rows)
                calls = sum(c for v,c in rows)
                need(wins==dp(table,f),"prefix DP")
                outcomes = None
                if w==(0,1):
                    outcomes = [table[turn(f,0,x,0)] for x in range(5)]
                    need(all(outcomes[x]==table[turn(f,c,x,o)]
                             for x,c,o in product(range(5),range(2),range(4))),"depends on decoy")
                    need(wins==closed(outcomes),"closed count")
                    checked += 1
                if i==7:
                    if j==0:
                        compact[f] = rows
                    groups[names[f]] = dict(hits=wins,calls=calls,net=100*wins-calls,labels=outcomes,
                                            change=compare(rows,compact[f]))
                else:
                    groups[names[f]] = [wins,calls]
            get = lambda v:(v["hits"],v["calls"]) if i==7 else v
            hits,calls = map(sum,zip(*(get(v) for v in groups.values())))
            arms[key] = dict(hits=hits,calls=calls,net=100*hits-calls,groups=groups,table=digest(table))
    main,control = (arms[k]["groups"] for k in ("set-77","set-70"))
    losses = [n for n in names if main[n]["net"]<control[n]["net"]]
    return dict(pins=L,worlds=manifest["worlds"],arms=arms,dp=12*64,closed=checked,losses=losses,
                sdk=False,default_allowed=False)


if __name__=="__main__":
    print(json.dumps(audit(*collect(*sys.argv[1:]),*load(*sys.argv[4:6])),sort_keys=True,separators=(",",":")))
