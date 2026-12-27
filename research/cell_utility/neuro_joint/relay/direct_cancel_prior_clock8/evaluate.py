"""Separate calendar differences, network increments and schedule delivery."""
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_quota8.evaluate import READ,BYTE,UNIT,SCOPES,loss,sender
from ..direct_cancel_quota8.service import ORDERS,PANELS,STATIC,status
from .schedule import PRIORS,MAIN,VIEWS,ratio
from .replay import support,quantize,unpack,TAGS


TABLES = dict(default=STATIC["default"],informed=STATIC["informed"])
for name,prior in PRIORS.items():
    TABLES["start/"+name] = {"1":quantize(prior[0]),"2":quantize(prior[1]),
                            "3":STATIC["default"]["3"]}
CHARGES = ("warm","bitmap","cold")
LOCAL = {k:k.split("/")[0]+"/local" for k in TAGS}


def tally(tools,tape):
    totals = {g:{k:0 for k in (*TABLES,*TAGS)} for g in VIEWS}
    cells = {g:{k:[0]*8 for k in TAGS} for g in VIEWS}
    counts = {g:0 for g in VIEWS}
    seen = set()
    for pair,p,data,bought in tape:
        check(pair not in seen,"repeat")
        seen.add(pair)
        c = sender(pair[0])
        y = status(tools,pair)
        support(p,y)
        check(bought is None or bought==y,"receipt")
        offers = unpack(data)
        values = {k:loss(tab[p],y) for k,tab in TABLES.items()}
        for k,row in zip(TAGS,offers,strict=True):
            values[k] = loss(row,y)
        for g in VIEWS if bought is not None else ("all",):
            counts[g] += 1
            for k,v in values.items():
                totals[g][k] += v
            for k in TAGS:
                cells[g][k][c] += values[LOCAL[k]]-values[k]
    return dict(counts=counts,loss=totals,by_cell=cells)


def setup(plan):
    return dict(warm=0,bitmap=plan["output"],cold=plan["output"]+plan["input"])


def summarize(parts,config):
    n = sum(x["counts"]["all"] for x in parts)
    paid = sum(x["counts"]["paid"] for x in parts)
    check(paid==sum(x["calls"] for x in config),"charges")
    output = {}
    for k in TAGS:
        plans = [x["contracts"][k] for x in config]
        extras = {j:sum(setup(plan)[j] for plan in plans) for j in CHARGES}
        wire = sum(plan["wire"] for plan in plans)
        start = "start/"+k.split("/")[0]
        viewed = {}
        for v in VIEWS:
            def cost(tag):
                return sum(x["loss"][v][tag] for x in parts)
            current = cost(k)
            shared,harm = [sum(F(*p["effects"][v][j]) for p in plans) for j in ("shared","harm")]
            by = [sum(x) for x in zip(*(r["by_cell"][v][k] for r in parts),strict=True)]
            check(sum(by)==cost(LOCAL[k])-current,"cells")
            vs_local = sum(by)-wire*BYTE
            price = paid*READ+wire*BYTE
            margins = [cost(j)-current-price for j in ("default","informed",start)]
            if k.endswith("/full"):
                check(current==cost(k.split("/")[0]+"/changed"),"idle savings")
            thresholds = {}
            for j in CHARGES:
                fee = F((extras[j]+wire)*BYTE,UNIT)
                thresholds[j] = ratio((harm+fee)/(shared+harm)) if shared+harm else None
            viewed[v] = dict(loss=current,local=vs_local,cell=by,net=margins,
                            shared=ratio(shared),harm=ratio(harm),cutoff=thresholds,
                            census=margins[0]-2000*READ*len(plans),
                            fill=margins[0]-(n-paid)*READ if v=="all" else None)
        success = {j:all(min(z["local"],*z["net"])>extras[j]*BYTE for z in viewed.values())
                   for j in CHARGES}
        output[k] = dict(wire=wire,setup=extras,views=viewed,success=success)
    return dict(events=n,paid=paid,arms=output)


def audit(tools,choice,tapes):
    scored = {}
    count = 0
    for order in ORDERS:
        parts = {}
        for side in PANELS:
            name = order+"/"+side
            part = tally(tools,tapes[name])
            count += part["counts"]["all"]
            parts[side] = part
        for scope,members in SCOPES.items():
            scored[order+"/"+scope] = summarize([parts[m] for m in members],
                                               [choice["panels"][order+"/"+m] for m in members])
    check(count==22208,"audited")
    return dict(audit_calls=count,primary=MAIN,prices=list(CHARGES),scenarios=scored,
                success=all(v["arms"][MAIN]["success"]["cold"] for v in scored.values()))
