"""Compare nine tip changes. Reconcile published measurements without importing peer branches."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

import subprocess
import sys

from .milestone19 import need

HERE = Path(__file__).parent
SUFFIX = (".md",".rs",".toml",".json",".py",".diff",".patch",".hia",".txt")


def run(repo):
    def git(*cmd):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),*cmd])
    snapshots = json.loads((HERE/"changes0937_refs.json").read_bytes())
    summary = {}
    data = {}
    for k,(a,b) in snapshots.items():
        need(b.startswith(k))
        raw = git("diff-tree","-r","--no-renames",a,b)
        spans = Counter()
        digest = sha256()
        for rec in raw.splitlines():
            meta,path = rec.split(b"\t",1)
            end = meta.split()[3].decode()
            need(meta.split()[4] in (b"M",b"A"))
            spans["paths"] += 1
            spans["rust"] += int(path.endswith(b".rs"))
            if k in ("f4466bba",) or not path.decode().endswith(SUFFIX):
                continue
            content = git("cat-file","blob",end)
            spans["read"] += 1
            spans["bytes"] += len(content)
            digest.update(rec+b"\0"+sha256(content).digest())
            if path.endswith(b".json"):
                try:
                    data[k,path.decode()] = json.loads(content)
                    spans["json"] += 1
                except ValueError:
                    spans["nonstandard_json"] += 1
        summary[k] = dict(spans,tree_diff=sha256(raw).hexdigest(),selected_digest=digest.hexdigest())
    def get(k,suffix):
        item, = [x for (group,name),x in data.items() if k==group and name.endswith("/"+suffix)]
        return item

    k = "64e529b4"
    studies = {}
    for name in ("airline","retail","mms_issue","mobile_data_issue","service_issue"):
        rows = get(k,"bridge_"+name+".json")
        need(len(rows)==4 and not set(studies)&set(rows))
        studies.update(rows)
    report = get(k,"bridge_score.json")
    reference = get(k,"scout_score.json")
    rivals = ("frozen","local","raw","reply","tool","role")
    totals = {key:Counter() for key in report["wins"]}
    counts = {key:Counter() for key in reference["wins"]}
    cells = 0
    for name,run in studies.items():
        trials = list(run["main"].values())
        need(len(trials)==3)
        for n,rows in run["series"].items():
            if n=="128":
                for method,v in rows.items():
                    for j,field in enumerate(("full","old_full")):
                        need(sum(F(rep[method][field]) for rep in trials)/3==F(v[j]))
                        cells += 1
            bits = {key:F(rows["soft"][0])>F(rows[key][0]) for key in rivals}
            bits["older"] = F(rows["soft"][1])>=F(rows["frozen"][1])
            bits["joint"] = all(bits.values())
            totals[n].update(bits)
            if n=="128":
                need(bits==report["gates"][name])
        row = run["series"]["128"]
        for method,v in reference["folds"][name].items():
            new = all(F(v[0])>F(row[c][0]) for c in rivals)
            old = F(v[1])>=F(row["frozen"][1])
            counts[method].update(dict(new=new,old=old,joint=new and old))
    need(report["wins"]==totals and reference["wins"]==counts)
    need(report["passed"]==(totals["128"]["joint"]==20))
    need(reference["passed"]==(counts["rollback"]["joint"]==20))
    for n,v in report["means"].items():
        for method,fields in v.items():
            for j,field in enumerate(("full","old_full")):
                need(sum(F(z["series"][n][method][j]) for z in studies.values())/20==F(fields[field]))
    bridge = dict(triples=cells,folds=len(studies),budgets={n:v["joint"] for n,v in totals.items()},
                  scouts={n:v["joint"] for n,v in counts.items()})

    k = "59cc36e1"
    search = get(k,"gepa_A.json")["results"]
    choices = get(k,"gepa_B.json")["groups"]
    review = get(k,"gepa_C.json")["groups"]
    index = get(k,"gepa_index.json")["results"]
    ledger = {}
    for domain,arms in search.items():
        for method,runs in arms.items():
            tally = Counter()
            b = choices[domain]
            c = review[domain]["decisions"][method]
            need(len(runs)==len(b["methods"][method])==len(c["diagnostic"])==16)
            for arow,brow,crow in zip(runs,b["methods"][method],c["diagnostic"],strict=True):
                cost = arow["cost"]
                need(cost["reads"]==cost["gepa_metric_calls"]==cost["cached"]+cost["predictions"])
                need(brow["candidate"]==arow["rule"] and brow["adopt"]==crow[0])
                need(brow["installed"]==(brow["candidate"] if brow["adopt"] else b["initial"]))
                tally.update({key:cost[key] for key in ("predictions","scans","cached")})
                tally["adopted"] += int(brow["adopt"])
            quick = index[domain][method]
            need(quick["predictions"]==tally["predictions"] and quick["old"]==tally["scans"])
            need(tally["adopted"]==c["adopted"])
            tally["indexed_scans"] = quick["new"]
            ledger[domain+"/"+method] = tally
    return dict(summary=summary,bridge=bridge,ledger=ledger)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
