"""Re-evaluate the newer comparison data, without rerunning upstream model training."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys
from scan_steps import material,check


def action(m):
    all_ = m["action_transfer/test.json"]["groups"]["all"]
    ns = m["action_transfer/timing.json"]["fit_ns"]
    decision = m["action_transfer/decision.json"]
    check(all_["episodes"]==1004 and sum(all_["by_class"])==6665 and all_["calls"]==2694)
    points = {}
    for seed in ("41","83","127"):
        q = {}
        for model in ("joint8","plain8","skip8","random"):
            name = model+("" if model=="random" else "_")+seed
            r = all_["models"][name]["free"]
            check(sum(r["by_class"])==r["correct"]==r["hits"]+3971-r["false_call"])
            q[model] = [r["complete"],r["hits"],r["false_call"],ns[name]]
        a = q["joint8"]
        resp = decision["rows"][seed]
        check(resp["prefixes"][-1]==a[0] and a[0]>q["random"][0])
        for model in ("plain8","skip8"):
            b = q[model]
            flags = dict(episodes=a[0]>b[0],call=a[1]>b[1],false=a[2]<b[2],faster=a[3]<b[3])
            check(flags==resp["gates"][model])
        check(not resp["passes"])
        points[seed] = q
    check(not decision["replace"])
    return points


def host(m):
    a = m["direct_compose_state/results.json"]
    b = m["direct_compose_splice/results.json"]
    check(a["commit"]==b["commit"])
    reports = {}
    for d in ("airline","retail"):
        for tag in ("train","held"):
            u = a["domains"][d][tag]
            v = b["domains"][d][tag]
            g,r = u["groups"],v["panels"]["matched"]["all"]
            check(u["keys"]==v["keys"] and r["cut"]==0 and r["valid"]==g["retain/n"] and r["n"]==g["all"])
            check(r["clean"]==g["clean/n"] and g["clean/extra"]==0)
            check(g["retain/extra"]==g["rollback/extra"])
            count = writes = errors = 0
            for t in u["teachers"].values():
                n = t["evaluated"]
                for mode in ("state","score"):
                    check(sum(t.get("retain/"+mode+"/"+x,0) for x in ("00","11"))==n)
                check(t["response_error_disagreement"]==0)
                count += n
                check(t["writes"]==t["calls"]-t["nonwriting"])
                writes += t["writes"]
                errors += t.get("error/ValueError",0)
            check(count==3*r["valid"] and writes>=r["writes"])
            reports[d+"/"+tag] = [count,r["writes"],errors,r["valid"],g["retain/extra"],r["clean"],
                                  r.get("reorder/reward",0),r.get("weave/reward",0),r.get("pool/reward",0),
                                  writes-r["writes"]]
    return reports


def students(m):
    def get(name):
        return m["cell_routing_20261226/"+name+".json"]
    teacher = get("open_teacher_q")["counts"]
    q = [teacher[k+"_train_small"][1] for k in ("free","once")]
    actual = {}
    calls = 0
    for label in ("text","s","q"):
        t = get("school_once_"+label)
        check(t["census"]["train"][2]==q[1])
        a = t["outputs"]
        check(a["both"]["rows"]==q[1])
        for r in a.values():
            check(r["coverage"]["test"][:3]==r["sdk"])
        actual[label] = [a[k]["sdk"][1] for k in ("both","bp_both","gold","bp_gold")]
    native = get("four_open")
    sdk = get("four_sdk_open")
    check(sdk["plans"]==native["plans"])
    paths = {}
    for k,v in native["runs"].items():
        metrics = [sum(a[name] for a in v["audits"]) for name in ("calls","recoveries","changes")]
        for sample in sdk["runs"][k].values():
            check(sample==[78,0,0])
            calls += sample[0]
        panels = get("ridge_open")["runs"][k]["measures"]
        for r in panels.values():
            check(r["native"]==r["central"]==r["exact"] and r["certified"]==r["bits"])
        paths[k] = metrics+[sum(r["bits"] for r in panels.values()),
                            sum(r["exact"][2] for r in panels.values()),
                            *[panels[t]["exact"][1] for t in ("original","earlier","fresh")]]
    return dict(q=q,results=actual,calls=calls,paths=paths)


def value(m):
    classes = []
    for r in m["student_teacher_crossfrontier/verify.json"]["retail"]:
        pos,neg = F(r["positive"]),F(r["negative"])
        check(pos/(pos+neg)==F(r["maximum_precision"]) and 4*pos<neg)
        check(neg/pos==F(r["miss_price_must_exceed"]))
        classes.append([r["retail_thresholds"],round(float(pos/(pos+neg)),6)])
    costs = m["follow/results.json"]["utility"]["all"]
    table = []
    for k in ("M0","M1","G1","N"):
        r = costs[k]
        check(r["full"]+r["wrong"]+r["empty"]==r["n"]==102)
        table.append([r["full"],r["wrong"],r["cents"]])
    return [classes,table]


def delivery(m):
    d = m["v10b_pacer_delivery/fixed.json"]
    check(not d["production"] and d["qualification"]=="HOLD_NO_GO")
    bad = []
    for x in d["fixed"]:
        for row in x["cases"]:
            for event in row.get("local_miss_witnesses",[]):
                if event["status"]!="before_admit":
                    continue
                check(event["before_ns"]>0 and not event["beyond_stop"])
                for label in ("continuous","gaps"):
                    check(event["height"] in row[label]["bins"]["before_admit"])
                check(event["declared_reader_height"]>=event["minimum_height"])
                bad.append([row["delta_ns"],event["height"],event["declared_reader_height"],
                            event["minimum_height"],event["before_ns"]])
    w = m["cell_v10b_owner_session/protocol.json"]
    n = w["operation_count"]*len(w["order"])
    check(all(sum(v)==n for v in w["schedules"].values()))
    return dict(misses=bad,stages=n,schedules=len(w["schedules"]))


def recalc(m):
    return dict(action=action(m),host=host(m),students=students(m),value=value(m),delivery=delivery(m),
                qualified=False)


if __name__=="__main__":
    print(json.dumps(recalc(material(Path(sys.argv[1]),"130")),sort_keys=True,separators=(",",":")))
