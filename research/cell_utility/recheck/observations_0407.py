"""Reconcile published counters at one private branch revision. No branch programs are executed."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from .verify import require


REV = "0e536a479bab3683cae51224a261a3cad4e7010b"
PREFIX = "research/seven_cell_robust_credit/"


def audit(repo):
    ids = {}
    def read(stem):
        path = REV+":"+PREFIX+stem+".json"
        raw = subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),"cat-file","blob",path])
        ids[stem] = sha256(raw).hexdigest()
        return json.loads(raw)
    live = read("seven_live_agentd")
    a = live["pre_format_test"]["acquisition"]
    scores = read("seven_live_score")
    require(a["orders"]==scores["orders"] and len(a["counts"])==7,"agent record")
    totals = {}
    for domain,table in scores["scores"].items():
        require(a["paid_bytes"][domain]==table["chosen"]["bytes"],"transfer")
        for method,trial in table.items():
            require(16*trial["correct"]-trial["reads"]==trial["net"],"charge")
            for key,num in trial.items():
                row = totals.setdefault(method,{})
                row[key] = row.get(key,0)+num
    require(totals["always"]["reads"]==a["acknowledged"]==a["counts"]["read_gate"],"actions")
    q = read("write_result")["total"]["reactive"]
    require(q["first_flip"]+q["first_agree"]==q["local_flip"]+q["local_agree"]==q["n"],"flip")
    require(q["n"]==sum(q[k] for k in ("lower_cost","same_cost","higher_cost")),"cost")
    credit = {k:q[k] for k in ("n","first_flip","local_flip","calendar_flip","useful","changed")}
    timing = {}
    for k in ("affinity","both"):
        x = read("intent_strict_"+k)
        require(x["strict"] and len(x["runs"])==6,"load")
        ns = [r["available_ns"] for r in x["runs"]]
        hits = sum(r["correct"] for r in x["runs"])
        require(all(r["code"]==0 and r["passed"]==(r["available_ns"]<=4*10**9)
                    for r in x["runs"]),"deadline")
        require(x["on_time"]==sum(n<=4*10**9 for n in ns),"batches")
        record = [tuple(r[t] for t in ("inputs","receipt","correct","n")) for r in x["runs"]]
        if k=="affinity":
            expected = record
        require(record==expected,"different outputs")
        timing[k] = dict(timely=x["on_time"],maximum_ns=max(ns),total=sum(r["n"] for r in x["runs"]),
                         correct=hits)
    language = {}
    for domain in ("banking","hotels"):
        report,extra = (read(p+"_"+domain+"_c") for p in ("nlu","label"))
        n = sum(report["sizes"].values())
        cardinality = sum(int(k)*v for k,v in report["sizes"].items())
        methods = report["summary"]
        for row in methods.values():
            require(row["n"]==n and row["target"]==cardinality,"support")
            require(row["correct"]==methods["base"]["correct"]+row["fixed"]-row["lost"],"change")
            require(abs(2*row["hits"]/(row["target"]+row["proposed"])-row["micro_f1"])<1.e-8,"f1")
        detail = {}
        for name,rows in extra["ordinary"].items():
            prior = methods[name]
            require(extra["selected"][name]=="original","selection")
            for row in rows.values():
                require(row["actual"]==cardinality and row["n"]==n and row["emitted"]==prior["proposed"],"size")
                require(prior["correct"]+row["fixed"]-row["lost"]==row["correct"]<=row["count_possible"],"retag")
            detail[name] = dict(correct=prior["correct"],restricted_ceiling=rows["original"]["count_possible"],
                               variants=[rows[k]["correct"] for k in ("1","4","16","64")])
        language[domain] = dict(tasks=n,labels=cardinality,baseline=methods["base"]["correct"],models=detail)
    return dict(revision=REV,source=ids,acquisition=totals,acknowledged=a["acknowledged"],
                rejected_test_failures=live["rejected_attempt"]["failed"],reactive=credit,
                batches=timing,nlu=language,external_consumption_verified=False,payments=0)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
