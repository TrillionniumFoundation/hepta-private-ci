"""Compare eight tip changes. Reconcile published measurements without importing peer branches."""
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
    snapshots = json.loads((HERE/"changes1013_refs.json").read_bytes())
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
            if k in ("33ed7ee7",) or not path.decode().endswith(SUFFIX):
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

    k = "264d8791"
    report = get(k,"workflow_score.json")
    panels = {}
    checked = 0
    for name,packed in report["panels"].items():
        rows = [get(k,f)[name] for f in report["files"]]
        need(len(rows)==6)
        wins = Counter()
        for r in rows:
            for method,means in r["means"].items():
                for key,value in means.items():
                    item = [F(v[method][key]) for v in r["by_pilot"].values()]
                    need(len(item)==2 and sum(item)==2*F(value))
                    checked += 1
            m = r["means"]
            flags = {n:F(m["soft"]["full"])>F(m[n]["full"]) for n in ("raw","reply","local","flat")}
            flags["tools"] = F(m["soft"]["tools"])>=F(m["flat"]["tools"])
            flags["joint"] = all(flags.values())
            need(flags==r["flags"])
            wins.update(flags)
        need(wins==packed["wins"])
        need({n:sum(r[n] for r in rows) for n in packed["census"]}==packed["census"])
        for method,means in packed["means"].items():
            for key,value in means.items():
                need(sum(F(r["means"][method][key]) for r in rows)==6*F(value))
                checked += 1
        for method,transfer in packed["transfer"].items():
            gaps = [[F(r["means"]["soft"][t])-F(r["means"][method][t])
                     for t in ("binary","full")] for r in rows]
            need(transfer==dict(gate_up=sum(x>0 for x,y in gaps),both_up=sum(min(x,y)>0 for x,y in gaps),
                               up_but_exact_lower=sum(x>0>y for x,y in gaps)))
        panels[name] = dict(census=packed["census"],joint=wins["joint"],
                            gate_up_exact_down=packed["transfer"]["flat"]["up_but_exact_lower"])
    need(not report["passed"])
    rust = get(k,"rust_four.json")
    need(rust["distinct_roles"]==4 and not rust["independent_consensus"] and
         not rust["distinct_control_organizations_verified"])
    k = "1b1e8041"
    dual = get(k,"project_dual.json")
    baseline = get(k,"project_C.json")["groups"]["telecom"]["used"]["nearest"]
    groups = dual["groups"]
    need(sum(row[0] for row in groups)==dual["cases"]==baseline["n"]//16==40)
    need(dual["raw_reasons"]==len(groups)==3)
    need(sum(row[2] for row in groups)==dual["limit"]==dual["bound"]+dual["price"]*dual["floor"])
    need(baseline["exact"]==dual["floor"]*16 and baseline["sum"]==dual["bound"]*16)
    need(dual["floor"]==21 and dual["price"]==3332)
    return dict(summary=summary,panels=panels,workflow_means=checked,
                rust_calls=rust["checked"]["calls"],independent_organizations=False,
                telecom=dict(price=dual["price"],conditional_total=dual["limit"],minimum_hits=dual["floor"],
                             maximum_F1=dual["bound"]/400000,groups=groups,raw_group_inputs_checked=False))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
