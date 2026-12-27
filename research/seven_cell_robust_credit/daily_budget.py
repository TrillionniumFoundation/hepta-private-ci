"""Compare bounded priority exchanges with matched city-day read counts after disclosure."""
from collections import Counter
from itertools import product
import json
import os
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import recorded
from grow_pool import account
from grow_reserve import online,prepare,priority,targets
from hour_numeric import BAD,MAX,Kernel
from metro_fit import prior,risk
from quarter_bare import mapped
from scale_audit import check
from settle_split_check import digest

SCALE = 4096
LIMIT = MAX*1000
PIN = "5fce4e31f756eec190e81e630f733ccf246d9059443b1728c771998731ee3c7a"


class Quota:
    def __init__(self,folder):
        self.opened = []
        self.calls = self.rejected = 0
        try:
            self.act = mapped(folder,PIN,"daily",self.opened)["remainder"]
        except Exception:
            self.close()
            raise

    def close(self):
        while self.opened:
            os.close(self.opened.pop())

    def __call__(self,p,q,minimum,ratio,available):
        check(all(type(n)==int and 0<=n<=BAD for n in (p,q,minimum,ratio,available)))
        valid = max(p,q,minimum)<=MAX and ratio<=SCALE and available<=LIMIT
        debit = max(q-p,0)
        wanted = valid and p>=minimum and p*SCALE>=ratio*q and available>=debit
        y = self.act(p,q,minimum,ratio,available)
        self.calls += 1
        check(y==(available-debit if wanted else BAD))
        self.rejected += int(not wanted)
        return y

    def test(self):
        for row in product((0,1,20*SCALE,MAX-1,MAX,MAX+1,BAD),repeat=2):
            for args in product((0,1,MAX,MAX+1,BAD),(0,1,1024,4095,4096,4097,BAD),
                                (0,1,MAX-1,MAX,LIMIT,LIMIT+1,BAD)):
                self(*row,*args)
        return dict(calls=self.calls,rejected=self.rejected)


def allocate(book,scores,codes,op,numer,minimum,ratio,credit):
    check(numer in (0,3) and 0<=credit<=LIMIT)
    spent = Counter()
    selected = set()
    source = set()
    balance = {}
    transfers = []
    attempts = 0
    for offered,risk_order,high,_ in book:
        cap = sum(offered.values())
        year = risk_order[0][1][:4]
        left = balance.setdefault(year,credit)
        owe = {k:v*numer//4 for k,v in offered.items()}
        fixed = set()
        for z in risk_order:
            if owe.get(z[0],0):
                fixed.add(z)
                owe[z[0]] -= 1
        check(not any(owe.values()) and len(fixed)<=cap)
        local = {s for s,t in fixed}
        pool = [v for v in risk_order if v not in fixed][:cap-len(fixed)]
        chosen = fixed.union(pool)
        source.update(chosen)
        for v in high:
            if spent[v[0]]>=4 or v[0] in local or codes[v]<900000:
                continue
            if not pool:
                break
            if v in chosen:
                pool.remove(v)
                continue
            donor = pool[-1]
            attempts += 1
            after = op(scores[v],scores[donor],minimum,ratio,left)
            if after==BAD:
                continue
            transfers.append((v,donor,left-after))
            chosen.remove(pool.pop())
            chosen.add(v)
            left = after
        check(len(chosen)==cap and fixed<=chosen)
        spent.update(k for k,t in chosen)
        selected.update(chosen)
        balance[year] = left
    check(sum(credit-b for b in balance.values())==sum(t[2] for t in transfers))
    check(sum(scores[k] for k in source)-sum(scores[k] for k in selected)<=sum(t[2] for t in transfers))
    return selected,source,transfers,balance,attempts

def market(city,root,api):
    if city=="Seattle":
        ranks,levels,old = prepare(root,api)
        return old,levels,ranks,priority(ranks,levels,old)
    model,_,missing = prior(root/"metroAB",api)
    visible = json.loads((root/"metroRuna"/"shown").read_bytes())
    ref = recorded("metro_scored.json")
    check(missing==ref["missing"] and digest(wire(visible))==ref["roster"])
    return risk(visible["requests"],model,api)


def evaluate(city,root,masks):
    if city=="Seattle":
        grid = recorded("grow_reserve.json")["grid"]
        for index in (0,3):
            for k,j in [("base",""),("free","_90_4")]:
                check(digest(wire(sorted(masks[index,k])))==grid[f"r{index}"+j]["digest"])
        return targets(root)
    path = root/"metroRuna"
    hidden,shown,actions = (json.loads((path/k).read_bytes()) for k in ("sealed","shown","actions"))
    ref = recorded("metro_scored.json")
    check(digest(wire(hidden))==ref["answers"] and digest(wire(actions))==ref["actions"])
    for key,title in [((0,"base"),"M8"),((3,"base"),"reserve"),((3,"free"),"R")]:
        match = {(name,rows[idx][0]) for name,rows in shown["requests"].items()
                 for idx in actions["positions"][name][title]}
        check(match==masks[key])
    return {(k,s):d for k,rows in shown["requests"].items()
            for (s,x),d in zip(rows,hidden["answer"][k],strict=True)}


def sweep(city,root,api,op):
    old,codes,values,seq = market(city,root,api)
    masks,log = {},{}
    for n in (0,3):
        base = masks[n,"base"] = online(seq,codes,n,0,0)
        settings = [("free",0,0,LIMIT),("floor",20,0,LIMIT)]
        settings += [(f"ratio{j}",20,j*1024,LIMIT) for j in (1,2,3,4)]
        settings += [(f"cap{j}",20,0,j*SCALE) for j in (0,20,100,500,2500)]
        for label,cost,ratio,limit in settings:
            mask,source,swaps,balances,attempts = allocate(seq,values,codes,op,n,cost*SCALE,ratio,limit)
            check(source==base)
            masks[n,label] = mask
            log[n,label] = swaps,balances,attempts
        check(masks[n,"free"]==online(seq,codes,n,900000,4))
    truth = evaluate(city,root,masks)
    check(values.keys()==truth.keys())
    results = {}
    for n in (0,3):
        base = account(truth,old,masks[n,"base"])
        results[f"{n}_base"] = base
        for key,(swaps,balances,attempts) in log.items():
            if key[0]!=n:
                continue
            now = account(truth,old,masks[key])
            save = sum(truth[p]-truth[q] for p,q,d in swaps)
            hit = 2*sum(int(truth[p]>20)-int(truth[q]>20) for p,q,d in swaps)
            check((save,hit)==(now["save"]-base["save"],now["hit"]-base["hit"]))
            now.update(attempts=attempts,accepted=len(swaps),credit=sum(t[2] for t in swaps),
                       transfers=digest(wire(swaps)),delta=[save,hit],balance=balances,
                       actual_price=sum(truth[p]-20 for p,q,d in swaps),
                       displaced=sum(truth[q]-20 for p,q,d in swaps))
            results[f"{n}_{key[1]}"] = now
    return dict(visible=len(values),results=results)


if __name__=="__main__":
    base,image,kernel = map(Path,sys.argv[1:])
    op = Quota(kernel)
    api = Kernel(image)
    try:
        cases = op.test()
        output = {city:sweep(city,base,api,op) for city in ("Seattle","NYC")}
        print(json.dumps(dict(development=True,unit=SCALE,tests=cases,hour=api.calls,
                              native=op.calls,rejected=op.rejected,rows=output),sort_keys=True,separators=(",",":")))
    finally:
        op.close()
        api.close()
