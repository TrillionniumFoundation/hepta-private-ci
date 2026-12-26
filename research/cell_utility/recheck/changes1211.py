"""Check costs, route replays, native counts and supplier claims without importing the studies."""
from collections import Counter
from fractions import Fraction as F
from itertools import permutations
import json
import sys

from .changes1115 import changes, need, HERE

FIELDS = ("false_call","missed","wrong_tool")


def dot(x,y):
    return sum((a*b for a,b in zip(x,y,strict=True)),F())


def clip(points,normal):
    output = []
    for a,b in zip(points,points[1:]+points[:1],strict=True):
        u,v = dot(a,normal),dot(b,normal)
        if u<=0:
            output.append(a)
        if (u<0<v) or (v<0<u):
            output.append(tuple((v*x-u*y)/(v-u) for x,y in zip(a,b,strict=True)))
    return output


def region(rows):
    points = [tuple(F(i==j) for j in range(3)) for i in range(3)]
    for r in rows:
        points = clip(points,r)
    need(all(sum(p)==1 and min(p)>=0 and all(dot(p,r)<=0 for r in rows) for p in points))
    area = abs(sum((p[0]*q[1]-q[0]*p[1] for p,q in zip(points,points[1:]+points[:1])),F()))
    return dict(corners=[list(map(str,p)) for p in points], fraction=str(area))


def saddle(table,claim):
    weights,mixture = (list(map(F,claim[k])) for k in ("tariff","mixture"))
    need(min(weights+mixture)>=0 and sum(weights)==sum(mixture)==1)
    upper = max(dot(row,weights) for row in table)
    lower = min(dot(col,mixture) for col in zip(*table,strict=True))
    need(lower==upper==F(claim["worst"]))
    need((upper<0)==claim["uniform_strict_possible"])
    need(max(sum(v)/3 for v in table)==F(claim["equal_worst"]))
    return upper


def dispatch(results,replay,pricing):
    need(pricing["error_order"]==list(FIELDS) and pricing["settlement_eligible"] is False)
    out = {}
    for kind in ("source","role"):
        matrix = []
        for d,group,n,count,_ in pricing["panels"]:
            scoring = results[d][group]
            pool = scoring["fixed"]["pool"]
            branch = scoring[kind]
            for row in (branch,pool):
                need(row["rows"]==n==row["correct"]+sum(row[f] for f in FIELDS))
                need(row["tool_correct"]+row["missed"]+row["wrong_tool"]==row["tools"])
                tasks = row["task_counts"]
                need(len(tasks)==count and list(map(sum,zip(*tasks,strict=True)))==
                     [n,row["correct"],pool["correct"]])
            need(branch["mac"]-scoring["single_mac"]==pricing[kind]["dense_extra_mac"])
            diff = [branch[f]-pool[f] for f in FIELDS]
            need(-sum(diff)==branch["correct"]-pool["correct"])
            matrix.append([F(v,n) for v in diff])
            need(diff==pricing[kind]["delta"][len(matrix)-1])
            if group=="all":
                r = replay[d][kind]
                need(r["decisions"]==sum(r["branches"])==n and
                     r["correct"]==branch["correct"] and r["effects"]==0)
        optimum = saddle(matrix,pricing[kind])
        box = region(matrix)
        need((F(box["fraction"])>0)==(optimum<0))
        record = dict(worst=str(optimum),region=box)
        if kind=="role":
            need(all(m<min(0,f,w) for f,m,w in matrix))
            floor = min(-m/(f-2*m+w) for f,m,w in matrix)
            candidate = (floor,1-2*floor,floor)
            need(0<floor<F(1,3) and max(dot(r,candidate) for r in matrix)==0)
            record.update(min_weight_supremum=str(floor),mac_price_supremum=str(-optimum/
                          pricing[kind]["dense_extra_mac"]))
        out[kind] = record
    return out


def suppliers(doc):
    counts = Counter()
    outcomes = {}
    for label,variants in doc["results"].items():
        for rule,record in variants.items():
            s = record["summary"]
            values = s["gains_640"]
            need(len(values)==16 and values[0]==0 and F(s["all"])==F(values[-1],640))
            need(s["best"]==[i for i,x in enumerate(values) if x==max(values)])
            need(F(s["opportunity"])==F(max(values)-values[-1],640))
            by_order = Counter()
            sums = [0]*4
            for order in permutations(range(4)):
                drops = mask = 0
                for j in order:
                    added = mask|(1<<j)
                    delta = values[added]-values[mask]
                    drops += delta<0
                    sums[j] += delta
                    mask = added
                by_order[drops] += 1
            need([by_order[i] for i in range(5)]==[s["orders"][str(i)] for i in range(5)])
            need(sum(sums)==24*values[-1] and len(s["rows"])==4)
            for j,row in enumerate(s["rows"]):
                deltas = [values[i|(1<<j)]-values[i] for i in range(16) if not i&(1<<j)]
                phi,last = F(sums[j],24*640),F(deltas[-1],640)
                need(phi==F(row["mean"]) and last==F(row["last"]))
                need(row["decreases"]==sum(x<0 for x in deltas))
                own = list(map(F,row["by_receiver"]))
                need(len(own)==4 and sum(own)==phi and phi-own[j]==F(row["others_mean"]))
                need(row["reversal"]==(phi>0>last))
                counts.update(dict(edges=8,harmful=row["decreases"],favorable=int(phi>0),
                                   opposite=int(phi>0>last),last_negative=int(last<0)))
            counts.update(dict(strict_gain=int(values[-1]>0),all_best=int(values[-1]==max(values))))
            outcomes[label+"_"+rule] = dict(safe_orders=by_order[0],best=s["best"],gap=s["opportunity"])
    need(len(outcomes)==16 and all(doc["counts"][k]==v for k,v in counts.items()))
    return dict(counts=dict(counts),panels=outcomes)


def acceptance(table,native):
    out = {}
    for domain in ("airline","retail"):
        profile = native[domain]
        out[domain] = {}
        for level,result in profile["levels"].items():
            rows = table[domain]["all"][level]
            error = {}
            for key in ("head","gap_matched"):
                v = rows[key]
                need(list(map(sum,zip(*v["group_counts"],strict=True)))==
                     [profile["positions"],result["accepted"],v["errors"]])
                need(v["accepted"]==result["accepted"]>=v["errors"]>=0)
                error[key] = v["errors"]
            out[domain][level] = dict(accepted=result["accepted"],errors=error)
    need(not table["pass"])
    return out


def calls(doc):
    method = doc["mcp"]
    need(method["received"]["unchanged"] and
         sum(method["received"]["method_calls"])==doc["requests"])
    need(method["verified"]==doc["requests"]+doc["episodes"])
    control = doc["controls"]["empty"]["outcomes"]
    records = {}
    for src,row in doc["students"].items():
        candidate = row["student"]
        need(row["unchanged"] and row["withdrawn"] and row["second_delivery"]["duplicate"]==1)
        need(candidate["fifths"]==5*candidate["ok"]-candidate["queries"])
        records[src] = candidate["fifths"]-control["fifths"]
    return dict(checked=method["verified"],net_fifths=records)


def main(hepta, chain):
    refs = json.loads((HERE/"changes1211_refs.json").read_bytes())
    h,data = changes(hepta,refs["hepta"],"a1a5d594")
    c,bridge = changes(chain,refs["chain"],"7670a910")

    def one(table,key,filename):
        value, = [v for (ref,path),v in table.items() if ref==key and path.endswith("/"+filename+".json")]
        return value

    def routed(name):
        return one(data,"9087d8ec",name)

    return dict(hepta=h,chain=c,
                dispatch=dispatch(routed("dispatch_results"),routed("dispatch_replay"),
                                  one(bridge,"889fbb36","pricing")),
                suppliers=suppliers(one(bridge,"6cd12716","market_suppliers")),
                accepted=acceptance(routed("head_results"),routed("native_head_result")),
                local_mcp=calls(one(data,"08d3144d","mcp_result")))


if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),sort_keys=True,indent=2))
