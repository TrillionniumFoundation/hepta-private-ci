from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from host import Controller
from host.adapter.receiver import Endpoint
from prefix import ACTIONS,DOMAINS,read,root,split
from stream_owner import require
from ..direct_observe.measure import register,score
from ..direct_observe.run import HERE as OBS,TEACHERS,delta,learn_audit,lock as earlier,select,stream,tick
from .catalog import actions,at,bit,choose,masks,masses,prepare,results,zeta


HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md","PROOF.md","run.py","catalog.py","test_catalog.py","test_replay.py",
         "../direct_observe/test_measures.py","../direct_observe/source.json","../direct_observe/results.json")


def lock():
    require(earlier()==json.loads((OBS/"source.json").read_bytes()),"earlier lock")
    return {f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES}


def calibrate(records,k):
    hist,denom = masses(records)
    table = zeta(hist,k)
    choices = choose(hist,table,k)
    data = {}
    for b,row in choices.items():
        data[b] = {p:dict(mask=m,episodes=table[0][m]/denom[0],rows=table[1][m]/denom[1])
                   for p,m in row.items()}
    return choices,data


def verify(selected,full,limited,receiver,mask,scorecard):
    """Check both episode authorization and prediction filtration individually."""
    replay = score(selected,full,limited,receiver)
    for (_,expected),(_,seen) in zip(full,limited,strict=True):
        for i,v in seen.items():
            p = expected[i]
            approved = p if p is None or p==0 or bit(p)&mask else None
            require(v==approved,"unexpected advice")
    c = replay["counts"]
    loss = replay["loss"]["limited"]
    require(abs(1-c.get("rejected",0)/c["episodes"]-scorecard["episodes"])<1e-13,
            "episode prediction")
    require(abs(loss["coverage"]-scorecard["represented"])<1e-13 and
            abs(loss["charged"]-scorecard["charged"])<1e-13,"charged loss")
    return dict(counts=c,loss=loss)


def panel(host,selected,teacher,complete,bits,mask,choices,primary,old_mask,old,phase):
    receiver = actions(complete,mask)
    streams,counters,timing = {},{},{}
    order = [("full",complete),("chosen",receiver)]
    if phase%2:
        order.reverse()
    for name,names in order:
        endpoint = Endpoint(host,names)
        streams[name],counters[name],timing[name],_ = stream(endpoint,selected,teacher,"catalog-"+name)
    require(counters["full"]==old["profiles"]["full"],"previous stream")
    start = tick()
    records = prepare(selected,bits,streams["full"])
    hist,denom = masses(records)
    base = tick()
    k = len(complete)
    table = zeta(hist,k)
    after = tick()
    values = results(hist,table,denom,choices,k)
    c0 = tick()
    scores = values[primary]["policies"]["chosen"]
    checked = verify(selected,streams["full"],streams["chosen"],receiver,mask,scores)
    profile = at(table,denom,old_mask)
    for key,m in (("full",(1<<k)-1),("limited",old_mask)):
        previous = old["loss"][key]
        policy = at(table,denom,m)
        require(abs(policy["represented"]-previous["coverage"])<1e-13 and
                abs(policy["charged"]-previous["charged"])<1e-13,"previous receiver")
    counts = checked["counts"]
    # Count complete rows separately from nonempty suggestions.
    check_rows = [(t,n) for (t,_,n,_),(stop,_) in zip(records,streams["chosen"],strict=True) if stop is None]
    size,covered = {},{}
    for t,_,n,_ in records:
        size[t] = size.get(t,0)+n
    for t,n in check_rows:
        covered[t] = covered.get(t,0)+n
    ratios = [covered.get(t,0)/n for t,n in size.items() if n]
    require(abs(sum(ratios)/len(ratios)-scores["rows"])<1e-13,"target coverage")
    require(counts.get("rejected",0)==counters["chosen"].get("denied",0),"denials")
    payload = dict(policies=values,prior=profile,always_reply=old["loss"]["full"]["always_reply"],
                   checked=checked,streams=counters,total_masks=1<<k)
    timing.update(order=list(streams),masses=delta(start,base),transform=delta(base,after),
                  all_budgets=delta(after,c0),audit=delta(c0,tick()))
    return payload,timing


def study(archive,domain,folder,old,phase):
    start = tick()
    tasks,gpt = read(archive,domain,"gpt")
    train,held = split(tasks)
    support,cal = train[:8],train[8:]
    require(cal and len(set(support+cal+held))==len(tasks),"independent tasks")
    complete = {k:k for k in ACTIONS[domain][1:]}
    bits = masks(complete)
    k = len(complete)
    primary = (k+1)//2
    train_eps = select(gpt,domain,support)
    subset = register((ep for _,ep in train_eps),complete)
    old_mask = sum(bits[key] for key in subset)
    prior = old["manifest"]
    require((root(support),root(held),root(subset))==(prior["support"],prior["held"],prior["registry"]),
            "inputs")
    before = tick()
    with closing(Controller(Path(folder)/domain,domain,clock=lambda:1,create=True)) as host:
        _,fitted,train_clock,source = stream(Endpoint(host,subset),train_eps,"gpt","training",True)
        _,_,actual,version = host._store._read()
        require(np.array_equal(actual,learn_audit(domain,train_eps)),"installed model")
        require(all(old["training"][key]==n for key,n in fitted.items()),"same training")
        installed = tick()
        calibration = prepare(select(gpt,domain,cal),bits)
        choices,coverage = calibrate(calibration,k)
        chosen = choices[primary]["chosen"]
        locked = tick()
        manifest = dict(support=prior["support"],held=prior["held"],calibration=root(cal),cal_count=len(cal),
                        primary=primary,old_mask=old_mask,decisions=root(coverage),k=k)
        panels,timing = {},{}
        for j,t in enumerate(TEACHERS):
            if t=="gpt":
                eps = gpt
            else:
                roster,eps = read(archive,domain,t)
                require(tasks==roster,"roster")
            selected = select(eps,domain,held)
            panels[t],timing[t] = panel(host,selected,t,complete,bits,chosen,choices,primary,old_mask,
                                        old["panels"][t],j+phase)
            require(host._store._read()[-1]==version,"shadow state")
        require(host.withdraw(source)==1 and not host._store._read()[2].any(),"withdrawal")
    total = tick()
    return (dict(manifest=manifest,training=fitted,choices=coverage,panels=panels),
            dict(total=delta(start,total),load=delta(start,before),fit=delta(before,installed),
                 training=train_clock,calibration=delta(installed,locked),panels=timing))


def run(archive,clock,phase):
    start = tick()
    source = lock()
    require(source==json.loads((HERE/"source.json").read_bytes()),"lock")
    require(phase in ("0","1"),"order")
    prior = json.loads((OBS/"results.json").read_bytes())
    require(prior["source"]==earlier(),"prior")
    records,times = {},{}
    with TemporaryDirectory() as folder:
        for j,d in enumerate(DOMAINS):
            records[d],times[d] = study(archive,d,folder,prior["domains"][d],j+int(phase))
    times["total"] = delta(start,tick())
    Path(clock).write_text(json.dumps(times,sort_keys=True,indent=1))
    status = all(p["policies"][d["manifest"]["primary"]]["strict"]
                 for d in records.values() for p in d["panels"].values())
    return dict(source=source,domains=records,success=status)


if __name__=="__main__":
    data = lock() if len(sys.argv)==1 else run(*sys.argv[1:])
    print(json.dumps(data,sort_keys=True,allow_nan=False,separators=(",",":")))
