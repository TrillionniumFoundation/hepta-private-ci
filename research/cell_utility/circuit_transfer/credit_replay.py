"""Public synthetic feedback only. The controller has no action executor."""
from contextlib import closing
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

import numpy as np

import credit_window as c
from credit_window import require,e
from host import Controller,LEARN,SHADOW


def replay_state(prior,history,blocked):
    counts = {}
    net = np.asarray(prior).copy()
    for g,v in history:
        if g not in blocked:
            net += v
            counts[g] = counts.get(g,np.zeros(c.K,np.int64))+v
    reduced = {g:(a-a.min()).tolist() for g,a in counts.items() if a.max()>a.min()}
    return int(net.argmax()),(len(history),sum(1<<g for g in blocked),reduced)


def diagnostic(actions,label,classes):
    z = []
    for a in range(classes):
        x = (actions==a).astype(int)
        z.append(tuple(x-x.min()))
    return z.count(z[label])==1


def merge(a,b):
    for k,v in b.items():
        if k.startswith("max_"):
            a[k] = max(a[k],v)
        else:
            a[k] += v


def run_block(rows,slots,table,role,heads,prior,keychain):
    totals = Counter(blocks=1)
    history = []
    seen = []
    dx = sha256()
    def open_window():
        return c.LocalWindow(*keychain,role,heads,prior,approve_scoring=True)
    live,retract = open_window(),open_window()
    gone = set()
    chosen = []
    def reject():
        raise AssertionError("touched withdrawn data")
    for i,(row,g) in enumerate(zip(rows,slots)):
        if g not in seen:
            seen.append(g)
        use = live.predict(i,g,lambda:row.x)
        expect = replay_state(prior,history,set())[0]
        require(use==(expect,int(table[i,expect])),"prequential")
        chosen.append(expect)
        totals["hits"] += int(use[1]==row.y)
        old,ticket = live.ledger.data,live.ticket[2]
        live.observe(i,g,lambda:int(row.y))
        require(not any(old) and not any(ticket),"old frame retained")
        if g in gone:
            require(retract.predict(i,g,reject) is None,"absent prediction")
            totals["blocked"] += 1
        else:
            u = retract.predict(i,g,lambda:row.x)
            leader = replay_state(prior,history,gone)[0]
            require(u==(leader,int(table[i,leader])),"continuation")
            retract.observe(i,g,lambda:int(row.y))
            totals["continued"] += int(bool(gone))
            totals["switch"] += int(u[1]!=use[1])
        history.append((g,(table[i]==row.y).astype(int)))
        _,full = replay_state(prior,history,set())
        require(live.ledger.view()==full,"all scores")
        totals["bytes"] += len(live.ledger.data)
        totals["max_bytes"] = max(totals["max_bytes"],len(live.ledger.data))
        totals["revealing"] += int(diagnostic(table[i],int(row.y),heads.shape[-1]))
        dx.update(bytes(use))
        # Rebuild a copy at every prefix and actually clear one local slot.
        for deleted in seen:
            copy = c.Ledger(prior)
            copy.replace(bytearray(live.ledger.data))
            before = copy.data
            copy.erase(deleted)
            winner,golden = replay_state(prior,history,{deleted})
            require(not any(before) and copy.view()==golden and
                    c.leader(prior,copy.view()[2])==winner,"single removal")
            dx.update(bytes([winner]))
            copy.close()
            totals["single"] += 1
        if i%8==3:
            target = next((s for s in seen if s not in gone),None)
            if target is not None:
                retract.erase(target)
                gone.add(target)
                totals["retractions"] += 1
        require(retract.ledger.view()==replay_state(prior,history,gone)[1],"after deletion")
        totals["positions"] += 1
    totals["end_bytes"] += len(live.ledger.data)
    for order in (seen,seen[::-1]):
        copy = c.Ledger(prior)
        copy.replace(bytearray(live.ledger.data))
        erased = set()
        for g in order:
            copy.erase(g)
            erased.add(g)
            require(copy.view()==replay_state(prior,history,erased)[1],"order")
            totals["ordered"] += 1
        require(len(copy.data)==9 and not copy.view()[2],"complete")
        copy.close()
    live.close()
    retract.close()
    require(not any(live.ledger.data) and not any(retract.ledger.data),"final")
    return totals,chosen,dx.digest()


def fold(folder,study,target,baseline):
    _,heads = e.basis(study,target)
    priors = e.initialize(study,target,heads)
    rows = study.collect(target,2)
    episodes = e.episodes(folder,study,target)
    table = e.evaluate_heads(rows,heads)
    require(sha256(heads.astype("<i8").tobytes()).hexdigest()==baseline["weights"],"heads")
    choices = []
    totals = Counter()
    dx = sha256()
    with TemporaryDirectory() as tmp:
        source = e.t.prefix.root(["public-simulation",target,study.domain])
        with closing(Controller(Path(tmp)/"state.sqlite",study.domain,create=True,clock=lambda:1)) as host:
            grants = tuple(host.grant(source,p,until=100,approved=True) for p in (LEARN,SHADOW))
            for role in (0,1):
                positions = [j for j,s in enumerate(rows) if s.x[0]==role]
                for start in range(0,len(positions),c.H):
                    ix = positions[start:start+c.H]
                    stream = [rows[i] for i in ix]
                    col = [episodes[s.sample] for s in stream]
                    aliases = {k:i for i,k in enumerate(dict.fromkeys(col))}
                    stats,took,data = run_block(stream,[aliases[k] for k in col],table[ix],role,
                                                heads,priors[role],(host,source,*grants))
                    choices.extend(took)
                    merge(totals,stats)
                    dx.update(data)
            require(host.withdraw(source)==2 and not host._store._read()[2].any(),"no host training")
    require(np.bincount(choices,minlength=c.K).tolist()==baseline["use"] and
            totals["hits"]==baseline["results"]["online"]["hits"] and
            totals["single"]==baseline["cost"]["erasures"],"reference")
    print(study.domain,target,totals["positions"],totals["single"],totals["revealing"],
          file=sys.stderr,flush=True)
    return dict(domain=study.domain,target=target,cost=dict(totals),trace=dx.hexdigest())


def run(folder):
    old = json.loads(Path(e.__file__).with_name("expert_prefix.json").read_bytes())["folds"]
    folds = []
    total = Counter()
    for domain in e.t.prefix.DOMAINS:
        study = e.t.prepare(folder,domain)
        for target in e.t.NAMES:
            val = fold(folder,study,target,old[len(folds)])
            folds.append(val)
            merge(total,val["cost"])
    return dict(folds=folds,total=dict(total),production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
