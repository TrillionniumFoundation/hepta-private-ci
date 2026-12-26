"""Freeze causal transitions by running the pinned simulator under every reachable policy."""
from base64 import b64encode
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from online_run import TEST,panel_cases
from ticket_env import STOP,Session,body,expert,need,runtime,scenario
from ticket_fit import SEEDS
from ticket_online import HERE,PairMap
from ticket_run import FIELDS,complete,outcome

BOOK = "c5579ab075a892a09ca2dc1d255f07da8be54c44c47af8a69e63d65b6852a377"
KEYS = (1368,1369)
BLOCK = 512
GROUPS = 8


def unpack(k):
    return bytes((k>>i)&1 for i in range(64))


def read(path):
    book = json.loads(Path(path).read_bytes())
    need(sha256(body(book)).hexdigest()==BOOK,"frozen rows")
    need(book["seeds"]==list(SEEDS),"models")
    mapper = PairMap(book["keys"])
    catalog = {}
    for k,*scores in book["scores"]:
        raw = unpack(k)
        active = mapper.index(raw)
        # A few arbitrary feature products are not reachable in the simulator.
        address = (0 if not active else 1<<KEYS.index(active[0])
                   if len(active)==1 and active[0] in KEYS else None)
        catalog[raw] = k,address,tuple(scores)
    lattice = json.loads((HERE/"online_lattice.json").read_bytes())
    by_state = {}
    for code,(seed,kind,delta) in lattice["choices"].items():
        if kind!="pair" or seed not in SEEDS:
            continue
        mask = sum(1<<KEYS.index(k) for k,d in delta)
        need((seed,mask) not in by_state and len(dict(delta))==len(delta),"unique map")
        by_state[seed,mask] = (code,tuple(dict(delta).get(k,0) for k in KEYS))
    for seed in SEEDS:
        full = by_state[seed,3][1]
        need(min(full)>0,"bounds")
        for m in range(4):
            need(by_state[seed,m][1]==tuple(d if (1<<j)&m else 0 for j,d in enumerate(full)),"subset")
    return catalog,by_state,lattice["tests"]


class Student:
    def __init__(self,catalog,seed,delta):
        model = SEEDS.index(seed)
        self.data = {row:(k,bit,s[model],s[model]+({0:0,1:delta[0],2:delta[1]}.get(bit,0)))
                     for row,(k,bit,s) in catalog.items()}
        self.delta = delta

    def decide(self,x):
        rows = [self.data[r.tobytes()] for r in x]
        need(rows[STOP][1]==0 and all(r[1] is not None for r in rows),"reachable profile")
        return max(range(len(rows)),key=lambda j:rows[j][3]),rows

    def choose(self,x):
        return self.decide(x)[0]


def episode(api,case,student,full,witnesses):
    session = Session(api,case)
    bit = 0
    query = []
    for _ in range(3+8*len(case.requests)):
        choices = session.view.candidates()
        j,rows = student.decide(session.view.features(choices))
        if j==STOP and any(r[1] for r in rows):
            y = choices.index(expert(session.view,case.style))
            query.append(y)
            a,bit,sa,_ = rows[y]
            b,zero,sb,_ = rows[STOP]
            need(bit in (1,2) and not zero and not student.delta[bit-1],"strict new support")
            need(sb-sa+1==full[bit-1],"same unit correction")
            need(witnesses.setdefault(bit,[a,b])==[a,b],"multiple preference types")
        session.apply(choices[j])
        if session.stopped:
            break
    z = session.evaluate()
    need(z["stopped"] and not any(z[k] for k in ("bad_close","duplicate","outside","errors")),"execution")
    raw = bytes([z["success"]+2*bit,z["calls"],z["writes"]])
    return raw,body([session.actions,complete(z),query,bit]),z


def collect(api,path,groups=range(GROUPS),*,start=70000):
    catalog,states,tests = read(path)
    students = [(s,m,Student(catalog,s,states[s,m][1])) for s in SEEDS for m in range(4)]
    traces = [sha256() for _ in students]
    tally = [Counter() for _ in students]
    names,witnesses,raw = [],{},bytearray()
    for r in groups:
        for j in range(BLOCK):
            c = scenario("dev",start+BLOCK*r+j)
            names.append(c.public_key())
            raw.extend(sum(g.state==name for g in c.requests) for name in ("Closed","Resolved"))
            for i,(seed,m,student) in enumerate(students):
                triplet,trace,z = episode(api,c,student,states[seed,3][1],witnesses)
                raw.extend(triplet)
                traces[i].update(trace)
                tally[i].update(z)
    need(len(names)==len(set(names)) and set(witnesses)=={1,2},"scope")
    need(len(raw)==len(names)*38,"frame")
    held = [c.public_key() for p in TEST for c in panel_cases(p)]
    need(not (set(held)&set(names)),"disjoint")
    terminal = [[tests[p]["summary"][states[s,m][0]][0][1] for p in TEST] for s,m,_ in students]
    data = dict(digest=sha256(raw).hexdigest(),input=sha256(body(names)).hexdigest(),
                groups=list(groups),count=len(names),fields=list(FIELDS),panels=list(TEST),final=terminal,
                traces=[t.hexdigest() for t in traces],totals=[complete(t) for t in tally],
                packed=b64encode(zlib.compress(raw,9)).decode())
    basis = []
    for bit in (1,2):
        a,b = witnesses[bit]
        basis.append([a,b,*[list(catalog[unpack(k)][2]) for k in (a,b)]])
    return dict(book=BOOK,basis=basis,rows=data)


def transfer(api,path,fixture):
    catalog,states,tests = read(path)
    need(fixture["book"]==BOOK,"basis")
    results = {}
    for origin in SEEDS:
        pairs = []
        for j,(a,b,va,vb) in enumerate(fixture["basis"]):
            k,h,u = catalog[unpack(a)]
            l,t,v = catalog[unpack(b)]
            need((a,b,1<<j,0,va,vb)==(k,l,h,t,list(u),list(v)),"witness")
            need(v[SEEDS.index(origin)]-u[SEEDS.index(origin)]+1==states[origin,3][1][j],"origin")
            pairs.append((a,b))
        for dest in SEEDS:
            def score(k):
                return catalog[unpack(k)][2][SEEDS.index(dest)]
            received = tuple(score(b)-score(a)+1 for a,b in pairs)
            need(received==states[dest,3][1],"receiver")
            for mode,delta in (("local",received),("copy",states[origin,3][1])):
                model = Student(catalog,dest,delta)
                result = {}
                mask = sum(1<<j for j,d in enumerate(delta) if d>=received[j])
                for p in TEST:
                    v = outcome(api,panel_cases(p),model.choose,[])
                    row = [v["score"],v["success"],v["trace"]]
                    check = row==tests[p]["summary"][states[dest,mask][0]]
                    need(mode!="local" or check,"local replay")
                    result[p] = dict(row=row,agrees=check)
                results[f"{origin}_{dest}_{mode}"] = dict(delta=delta,active=mask,results=result)
    return results


if __name__=="__main__":
    api = runtime(sys.argv[1])
    if len(sys.argv)==3:
        data = collect(api,sys.argv[2])
    else:
        data = transfer(api,sys.argv[2],json.loads(Path(sys.argv[3]).read_bytes()))
    print(body(data).decode())
