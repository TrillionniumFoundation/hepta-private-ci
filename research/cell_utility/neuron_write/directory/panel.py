"""Reconstruct all four public samples, then scan every scope without consulting evaluation labels."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from ..context.boundary import Clause
from ..context.route import EMPTY
from ..context.train import HERE as PARENT,read,sample,args
from ..replay import timed,save
from ..scope.evaluate import held,examples
from ..scope.score import POS,KEEP
from ..solve import need
from ..source import load
from .population import entry,profile,curve,enrolled

HERE = Path(__file__).parent


def dataset(folder,model,repo):
    _,tok,*_ = load(model,repo)
    last = read(PARENT/"sealed.json")
    blocks,history,patterns,table,check = sample(folder,tok,last["seed"])
    need(check==last["pool"])
    history.append((blocks,last["seed"]))
    ext,sig = held(folder)
    need(sig==read(PARENT/"results.json")["examples"])
    queries,gates = [],[]
    for groups,seed in history:
        for bank in groups:
            i = len(gates)
            need(len(bank)==32)
            clauses = Clause(bank,table)
            gates.append(clauses)
            rows = examples(bank,ext,patterns,table,seed)
            for k,part in rows.items():
                queries.extend((i,k,text,i*32+j if k in POS else -1) for text,j in part)
        print("loaded",len(gates),len(queries),flush=True)
    need(len(gates)==54 and len(queries)==25920)
    return queries,gates


def scan(text,gates):
    return {i:z for i,g in enumerate(gates) if (z:=entry(g,i,text))!=EMPTY}


def evidence(queries,routes):
    hist = {k:Counter() for k in POS+KEEP}
    observed = Counter()
    labels = defaultdict(set)
    for (i,k,text,expected),hits in zip(queries,routes,strict=True):
        hist[k][profile(hits,i,expected)] += 1
        observed[k+"_candidates"] += len(hits)
        observed[k+"_multiple"] += int(len(hits)>1)
        choice,n = enrolled(hits)
        observed[k+"_active"] += int(choice>=0)
        if k in POS:
            observed[k+"_correct"] += int(choice==expected)
            labels[text].add(expected)
        if i>=40 and k=="near":
            j,_ = enrolled({a:x for a,x in hits.items() if a>=40})
            observed["previous_near"] += int(j>=0)
    need(observed["previous_near"]==19)
    observed["positive_literal_conflicts"] = sum(len(z)>1 for z in labels.values())
    digest = sha256()
    for a,v in zip(queries,routes,strict=True):
        digest.update(json.dumps([a,sorted(v.items())],separators=(",",":")).encode("utf8"))
    return dict(checked=len(queries),digest=digest.hexdigest(),direct=observed,
                distribution=curve(hist,54),banks=54,adoptions=0)


if __name__=="__main__":
    f,m,r,o = args()
    (queries,gates),load_time = timed(lambda:dataset(f,m,r))
    routes,dense = timed(lambda:[scan(text,gates) for _,_,text,_ in queries])
    report = evidence(queries,routes)
    save(o/"panel.json",report)
    save(o/"dense.json",dict(load=load_time,scan=dense))
    print(report["direct"])
