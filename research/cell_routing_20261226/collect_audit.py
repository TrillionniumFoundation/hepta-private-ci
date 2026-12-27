"""Audit complete physical reductions, equal models and held decisions with a row-wise reference."""
from base64 import b64decode
from hashlib import sha256
from pathlib import Path
import json
import sys

from ballot_learn import measure
from collect_inputs import fixtures
from collect_kernel import COUNT,D,U,need
from collect_peer import BYTES,decode,members
from collect_stats import ORDER,VIEWS,body,digest
from three_coverage import mask
from three_panel import streams


def central(rows,queries,key):
    """Integer row outer products and independent elimination in rational arithmetic."""
    view,epoch = key
    normal = [[0]*(D+4) for i in range(D)]
    count = 0
    for idx,l,q,t in rows:
        if epoch=="early" and idx>=64:
            continue
        y = t[0]|t[2]|(t[1] if epoch!="without_q" else 0)
        if not y:
            continue
        count += 1
        v = l if view=="terms" else q
        a = v+[(y>>j)&1 for j in range(4)]
        for i,x in enumerate(v):
            dst = normal[i]
            for j,r in enumerate(a):
                dst[j] += x*r
    raw = [normal[i][j] for i in range(D) for j in range(i,D)]
    raw += [r[j] for r in normal for j in range(D,D+4)]
    need(len(raw)==COUNT,"triangle")
    # Fraction-free all-row elimination, reconstruct the solution with the signed determinant.
    for i,row in enumerate(normal):
        row[i] += 4*U**2
    previous = 1
    for j in range(D):
        pivot = normal[j][j]
        need(pivot>0,"positive matrix")
        for i in range(D):
            if i==j:
                continue
            row = normal[i]
            m = row[j]
            for k in range(D+4):
                if k>=j or k==i:
                    row[k],remainder = divmod(pivot*row[k]-m*normal[j][k],previous)
                    need(not remainder,"reference division")
        previous = pivot
    need(all(v==(previous if i==j else 0) for i,row in enumerate(normal)
             for j,v in enumerate(row[:D])),"reference diagonal")
    params = [r[D:] for r in normal]
    result = []
    for x in queries[VIEWS.index(view)]:
        out = 0
        for j in range(4):
            v = sum(x[i]*params[i][j] for i in range(D))
            if v*2>=previous:
                out |= 1<<j
        result.append(format(out,"x"))
    return raw,count,digest([previous,params]),"".join(result)


def read(root,stage,rank):
    doc = json.loads((root/f"peer{stage}_{rank}.json").read_bytes())
    p = b64decode(doc["frame"],validate=True)
    row = doc["note"]
    need(row["packet"]==sha256(p).hexdigest() and row["first"] is True and row["stage"]==stage and
         row["rank"]==rank and row["native"]==[16,10,1] and len(row["timing"])==stage,"receipt")
    return p,row


def review(root,queries,parts):
    cache = {}
    wires = {}
    rows = []
    for j in range(3):
        for i in range(4):
            p,rec = read(root,j,i)
            expected = [wires[t,i^(1<<t)] for t in range(j)]
            need(expected==rec["inbound"] and digest(parts[i]["scope"])==rec["scope"],"delivery")
            wires[j,i] = rec["packet"]
            received = decode(p,i,j,rec["scope"])
            need(rec["statistics"]==digest(received),"statistics")
            bits = members(i,j)
            if bits not in cache:
                allrows = [r for l in range(4) if (bits>>l)&1 for r in parts[l]["rows"]]
                cache[bits] = [central(allrows,queries,key) for key in ORDER]
            for key,store,want,got in zip(ORDER,received,cache[bits],rec["estimators"],strict=True):
                raw,n,solution,plan = want
                need(raw==store and key==(got["view"],got["epoch"]) and
                     (n,solution,plan)==(got["n"],got["solution"],got["actions"]),"independent fit")
            rows.append(rec)
    need(len(cache)==7,"components")
    return rows


def combined(rows):
    # Each rank is responsible for two fixed evaluation families, one in each half.
    _,held = streams()
    outputs = {}
    report = {}
    for j in range(3):
        layer = {}
        for n,(view,epoch) in enumerate(ORDER):
            actions = []
            for i in range(4):
                v = rows[4*j+i]["estimators"][n]
                need(view==v["view"] and epoch==v["epoch"],"model")
                actions.append(v["actions"])
            plan = [mask(actions[k//64%4][k]) for k in range(512)]
            groups = []
            for i in range(4):
                ix = [k for k in range(512) if k//64%4==i]
                groups.append(measure([plan[k] for k in ix],[held[k] for k in ix]))
            full = measure(plan,held)
            need(full==list(map(sum,zip(*groups,strict=True))) and full[-1]==2880,"aggregate")
            tag = view+"_"+epoch
            layer[tag] = dict(counts=full,ranks=groups,plan=digest(plan))
            outputs[str(j)+"_"+tag] = plan
        report[str(j)] = layer
    checks = {}
    for key in report["0"]:
        changes = []
        for a,b in (("0","1"),("1","2"),("0","2")):
            u,v = report[a][key],report[b][key]
            add = [q[4]-p[4] for p,q in zip(u["ranks"],v["ranks"],strict=True)]
            diff = v["counts"][4]-u["counts"][4]
            net = 100*diff+u["counts"][5]-v["counts"][5]
            need(sum(add)==diff,"per-rank benefits")
            changes.append(dict(per_rank=add,delta=diff,net=net,positive=diff>0 and min(add)>=0))
        checks[key] = changes
    return outputs,dict(results=report,changes=checks,clear={k:checks[k+"_full"][2]["positive"] for k in VIEWS},
                        decisions=digest(outputs),records=digest(rows),wire=BYTES*8)


def publish(root,public,dest):
    queries,parts = fixtures(public)
    records = review(root,queries,parts)
    plans,audit = combined(records)
    dest.mkdir(mode=0o700)
    for i,k in enumerate(("solo","pair","global")):
        (dest/f"collect_{k}.json").write_bytes(body(records[4*i:4*i+4])+b"\n")
    (dest/"collect_plans.json").write_bytes(body(plans)+b"\n")
    (dest/"collect_report.json").write_bytes(body(audit)+b"\n")
    print(audit["clear"],audit["decisions"])


if __name__=="__main__":
    publish(*map(Path,sys.argv[1:]))
