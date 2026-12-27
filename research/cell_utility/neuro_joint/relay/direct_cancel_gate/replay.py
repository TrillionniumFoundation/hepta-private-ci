"""One shared first decision, independent additive control branches and audit."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_read.task import query,account_split
from ..direct_cancel_cells.model import classify,loss,category
from ..direct_cancel_value.replay import partition,pack_tables,q
from ..direct_cancel_value.value import PRICES,posterior
from ..direct_cancel_tail.replay import profile
from ..direct_cancel_dual.solve import solve
from .decide import RULES,EXTRAS,first,certify,offer
from .gate import native


def block(fx,u,k,live,bill,position,lib,cases):
    entries = {}
    base = None
    for price in PRICES:
        case,legs = profile(fx,u,k,live)
        bill["details"] += 1
        if base is None:
            base = case,legs
            before = posterior(case.base,legs,1)
        check(base==(case,legs),"fixture")
        idx = first(case.base,legs,F(price))
        status = None
        if idx is not None:
            status = category(query(fx.tools,case.keys[idx]))
            bill["first"] += 1
        for extra in EXTRAS:
            current,info,plans = offer(case.base,legs,idx,status,F(price)+F(extra),position,lib,cases)
            records = {}
            for name,(j,act,after,net) in plans.items():
                check(after==current,"same prefix")
                val = None
                if j is not None:
                    check(j!=idx and idx is not None,"fresh")
                    val = category(query(fx.tools,case.keys[j]))
                    bill["second"] += 1
                records[name] = j,act,val,net
            entries[price+"+"+extra] = idx,status,current,info,records
    return partition(base[0].keys),(before,entries)


def select(fx,reverse,training):
    _,held = account_split(fx.accounts)
    live = {name:pack_tables(v["counts"])[0]["date"] for name,v in training["tables"].items()}
    data = {}
    bills = {k:Counter() for k in live}
    positions = {k:j for j,(k,u) in enumerate(sample(fx,held,False))}
    cases = []
    solve.cache_clear()
    certify.cache_clear()
    with native() as lib:
        for k,u in sample(fx,held,reverse):
            tag,full = block(fx,u,k,live["full"],bills["full"],positions[k],lib,cases)
            found = {"full":full}
            if tag!="mixed":
                check_tag,found[tag] = block(fx,u,k,live[tag],bills[tag],positions[k],lib,cases)
                check(check_tag==tag,"panel")
            data[k] = tag,found
    h = sha256()
    for k in sorted(data):
        tag,found = data[k]
        for name,(before,entries) in sorted(found.items()):
            h.update(encoded([tag,name,*map(str,before)])+b"\n")
            for key,(idx,status,current,info,records) in sorted(entries.items()):
                h.update(encoded([key,idx,status,*map(str,current),
                                  {t:str(v) for t,v in info.items()}])+b"\n")
                for rule,(j,act,val,net) in sorted(records.items()):
                    table = None if act is None else [str(x) for row in act for x in row]
                    h.update(encoded([rule,j,table,val,str(net)])+b"\n")
    return dict(commitment=h.hexdigest(),calls=bills,native_cases=len(cases)),data,cases


def update(rows,record,label,case,answers):
    statuses = tuple(category(answers[key]) for key in case.keys)
    before,entries = record
    for key,(idx,status,current,info,records) in entries.items():
        price,extra = map(F,key.split("+"))
        if idx is not None:
            check(status==statuses[idx],"initial observation")
        old = loss(current,label)
        common = loss(before,label)-old-price*(idx is not None)
        counts,metrics = rows[key]
        counts.update(info)
        counts["tasks"] += 1
        counts["first"] += int(idx is not None)
        counts["base"] += common
        counts["hits"] += int(classify(current)==label)
        for rule,(j,act,val,net) in records.items():
            c = metrics[rule]
            if j is not None:
                check(val==statuses[j] and j!=idx,"follow-up observation")
                cost = price+extra
                answer = act[val]
                outputs = [answer] if rule=="model" else [act[v] for i,v in enumerate(statuses) if i!=idx]
                c["buy"] += 1
                c["multi"] += int(len(statuses)>2)
            else:
                cost,answer,outputs = F(0),current,[current]
            realized = old-loss(answer,label)-cost
            scores = [old-loss(x,label)-cost for x in outputs]
            mean = sum(scores)/len(scores)
            if rule!="model":
                check(mean>=net>=0,"guarantee")
                c["floor"] += net
            c["sample"] += realized
            c["losses"] += int(realized<0)
            c["expected"] += mean
            c["neg"] += int(mean<0)
            c["possible"] += int(min(scores)<0)
            c["hits"] += int(classify(answer)==label)
            c["fee"] += cost
            c["total"] += mean+common


def finish(rows):
    results = {}
    for key,(counts,metrics) in rows.items():
        n = counts["tasks"]
        counts["cap"] = q(counts.get("cap",F(0))/max(1,counts["chances"]))
        counts["base"] = q(counts["base"]/n)
        table = {}
        for rule,c in metrics.items():
            table[rule] = {k:q(v/n) if isinstance(v,F) and k!="fee" else q(v) if k=="fee" else v
                           for k,v in c.items()}
            table[rule].setdefault("buy",0)
            table[rule].setdefault("multi",0)
        results[key] = dict(common=counts,policies=table)
    return results


def score(fx,reverse,numbers,data):
    _,held = account_split(fx.accounts)
    groups = defaultdict(lambda:defaultdict(lambda:(Counter(),defaultdict(Counter))))
    audit = Counter()
    for k,u in sample(fx,held,reverse):
        why,case,problem,answers,label = inspect(fx,u,k)
        check(not problem,"valid audit")
        tag,found = data[k]
        check(partition(case.keys)==tag,"panel")
        audit["details"] += 1
        audit["status"] += len(answers)
        audit[tag] += 1
        update(groups["all"],found["full"],label,case,answers)
        if tag!="mixed":
            check(not numbers[tag]&{flight for flight,day in answers},"disjoint")
            update(groups["matched"],found["full"],label,case,answers)
            update(groups["unseen"],found[tag],label,case,answers)
            update(groups["unseen"+tag],found[tag],label,case,answers)
    return dict(audit=audit,panels={k:finish(v) for k,v in groups.items()})
