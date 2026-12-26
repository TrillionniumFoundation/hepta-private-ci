"""Compare the signed service trajectory with fresh calls in the pinned tau2 domain."""
from collections import Counter
import json
from pathlib import Path
import sys

from agentd_hia import PIN
from priced_audit import solve
from priced_supervise import expected
from tele_driver import groups
from tele_fit import assess,bill,bits,read
from tele_live import LOCK
from tele_policy import Ops,Reader,Ticket,check,decide,digest,disclosed,dump,fixed,pin
from tele_read import DETAIL,HERE,LOOKUP,SIM,Simulator
from tele_policy import RESET


def original(repo):
    raw = {}
    for phase in ("dev","B","C"):
        tasks,train,use = groups(repo,phase)
        raw[phase] = [k for k in use if disclosed(tasks[k])[2].startswith("Your phone")]
    a = [k for k in train if disclosed(tasks[k])[2].startswith("Your phone")]
    paths = [[a[i],raw["dev"][i],raw["dev"][i+6],a[i+6],raw["B"][i],raw["C"][i],raw["C"][i+6]]
             for i in range(6)]
    note = read("tele_tapes.json")
    check(pin(dump(paths))==note["ids"] and len(set(sum(paths,[])))==42,"path order")
    for k,v in note["sources"].items():
        check(digest(HERE/k)==v,"fixed observation code")
    return tasks,paths


def perform(api,sim,task,route):
    number,away,reason = disclosed(task)
    check(reason.startswith("Your phone"),"service")
    case = sim.open(task["initial_state"])
    reader = Reader(Ticket(case).invoke,number)
    pred = decide(api,reader,True,int(away),route) if route!=3 else fixed(reader,True,int(away),False)
    goal,extra = bits(task)
    score = assess(pred,goal,extra,bill(case.audit))[3]
    ops = []
    check(case.audit[0]==LOOKUP,"customer")
    for i,call in enumerate(case.audit):
        if call==DETAIL and 32 not in ops:
            ops.append(32)
        elif call==SIM and case.audit[i-1]!=RESET:
            ops.append(33)
        elif call==RESET:
            ops.append(34)
    return [pred,ops,score],case.audit


def verify(repo,folder,record=None):
    api = Ops(folder)
    sim = Simulator(repo)
    tasks,paths = original(repo)
    alts = read("tele_tapes.json")["alternatives"]
    data = None
    if record is not None:
        data = json.loads(record.read_bytes())
        check(data["terminal"]==PIN and data["controller"]==LOCK and
              data["source"]==digest(HERE/"tele_live.py") and
              data["input"]==read("tele_tapes.json")["inputs"] and len(data["records"])==48,"artifacts")
    full,totals,decisions,sums = [],Counter(),Counter(),Counter()
    outcomes = []
    costs = Counter()
    try:
        for i,window in enumerate(paths):
            for j,options in enumerate(alts):
                left,right = options
                number = len(full)
                # First obtain an independent counterfactual price for every initial observation.
                experiments = []
                for pos,k in enumerate(window):
                    branches = [perform(api,sim,tasks[k],r)[0] for r in options]
                    experiments.append(branches)
                prices = [(r[2]-l[2])//16 for l,r in experiments[:6]]
                check(all(16*p==r[2]-l[2] for p,(l,r) in zip(prices,experiments[:6],strict=True)),"units")
                actual = solve(prices)
                trace,base = expected(prices)
                check(dict(base,counts=actual["counts"])==actual,"sequence")
                if data is not None:
                    check(actual==data["records"][number]["host"],"signed trajectory")
                rows = []
                for pos,action in zip((0,0,1,1,2,3,3,4,4,5),actual["actions"],strict=True):
                    case = tasks[window[pos]]
                    played,calls = perform(api,sim,case,options[action])
                    contrast,other = perform(api,sim,case,options[1-action])
                    costs.update(used=len(calls),matched=len(other))
                    check(experiments[pos][action]==played and experiments[pos][1-action]==contrast,"replay")
                    rows.append([pos,action,played,contrast])
                first,second = actual["recovered"]
                cold,new = perform(api,sim,tasks[window[6]],options[second])
                costs.update(cold=len(new))
                value = dict(host=actual,effects=pin(dump(rows)),cold=cold,trace=pin(dump(trace)))
                if data is not None:
                    check(data["records"][number]==value,"remote actions, effects and cold task")
                full.append(value)
                totals.update(actual["counts"])
                decisions["".join(map(str,actual["adopted"]))] += 1
                gaps = [experiments[p][v][2]-experiments[p][0][2] for p,v in ((2,first),(5,second),(6,second))]
                sums.update(zip_values(gaps))
                outcomes.append([i,j,*actual["adopted"],first,second,*gaps])
    finally:
        api.close()
    summary = dict(code={p:digest(HERE/p) for p in ("tele_live.py","tele_actual.py","priced_audit.py",
                   "tele_tapes.json","priced_supervise.py","priced_trial.rs","agentd_hia.py","quarter_bare.py")},
                   verified_remote=record is not None,uses=costs,checks=totals,decisions=decisions,
                   n=len(full),groups=len(paths),history=pin(dump(full)),deltas=sums,items=outcomes)
    if record is not None:
        summary["receipt"] = digest(record)
    return summary


def zip_values(gaps):
    return dict(zip(("C1","C2","cold"),gaps,strict=True))


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
