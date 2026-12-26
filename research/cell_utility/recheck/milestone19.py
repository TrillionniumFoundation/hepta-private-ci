"""Verify the new main publication and exact scalar identities, without executing upstream code."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

PREV = "49b9125c1ada1a8ecf43be6065442b668c28d937"
HEAD = "1ff179725961c5d5ddff85e402868ece00ecab0e"
ROOT = "research/wsp_continuation_20261225_3b67/"
MANIFEST = "MILESTONE_19_PUBLICATION.json"


def need(ok):
    if not ok:
        raise ValueError("inconsistent publication")


def audit(row):
    a,b = [{k:F(x) for k,x in row[t].items()} for t in ("baseline","composite")]
    for r in (a,b):
        need(r["tail_mass_strict"]<=F(1,20)<=r["tail_mass_weak"])
        need(r["risk"]==r["eta"]+20*r["hinge"])
        need(r["J"]==r["mean"]-r["risk"]/4-r["calls"]/100)
    changes = {k:F(x) for k,x in row["actual_changes"].items()}
    need(set(changes)=={"mean","calls","risk","J"})
    need(all(b[k]-a[k]==v for k,v in changes.items()))
    need(F(row["fixed_eta"])==a["eta"])
    vec = {k:F(x) for k,x in row["vector_change"].items()}
    need(vec["calls"]==changes["calls"] and vec["mean"]==changes["mean"])
    lower = vec["mean"]-5*vec["hinge"]-vec["calls"]/100
    need(0<lower==F(row["J_lower"])<=changes["J"])
    need(changes["J"]-lower==(a["risk"]+20*vec["hinge"]-b["risk"])/4)
    need(row["abstract_world_indexed_policy_only"] and not row["production_eligible"]
         and not row["parameter_realizability_verified"])
    return dict(change={k:float(v) for k,v in changes.items()},fixed_lower=float(lower),
                optimized_threshold_gain=float(changes["J"]-lower),prior=float(a["J"]),joint=float(b["J"]))


def targets(d):
    names = ("Q_targets","terminal_winner_matches","terminal_winner_mismatches","Q_halfspaces",
             "strict_halfspaces","positive_rows","changed_rows","terminal_parent_switch_targets")
    total = Counter()
    ticks = d["ticks"]
    need(len(ticks)==7)
    for i,t in enumerate(ticks):
        need(t["tick"]==i and all(type(t[k]) is int and t[k]>=0 for k in names))
        need(t["changed_rows"]==sum(t[k] for k in names[:3]))
        need(t["Q_halfspaces"]==4*t["Q_targets"] and t["strict_halfspaces"]<=t["Q_halfspaces"])
        total.update({k:t[k] for k in names})
    need(total["changed_rows"]==d["changed_rows"]==377 and total["positive_rows"]==d["positive_rows"])
    need(total["Q_targets"]==d["Q_target_rows"]==91 and d["terminal_target_rows"]==286)
    need(d["target_only_necessary_conditions"] and not d["shared147_solution_verified"])
    return dict(total=total,maximum_preserved_terminal_order=377-total["terminal_winner_mismatches"],
                disagreements=[t["terminal_winner_mismatches"] for t in ticks])


def run(root):
    def git(*cmd):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(root),*cmd])
    paths = set(git("diff","--no-renames","--name-only",PREV,HEAD).decode().splitlines())
    oid = {}
    for line in git("ls-tree","-r",HEAD,"--",ROOT).decode().splitlines():
        row,path = line.split("\t",1)
        if path in paths:
            oid[path[len(ROOT):]] = row.split()[-1]
    manifest = json.loads(git("cat-file","blob",oid[MANIFEST]))
    files = manifest["files"]
    need(len(paths)==len(oid)==len(files)+1 and {r["path"] for r in files}==set(oid)-{MANIFEST})
    need(not manifest["checkpoint_or_individual_TRAIN_arrays_included"])
    raw = {}
    for item in files:
        k = item["path"]
        need(oid[k]==item["git_blob"])
        blob = git("cat-file","blob",oid[k])
        need(len(blob)==item["bytes"] and sha256(blob).hexdigest()==item["sha256"])
        raw[k] = blob
    multi = "e6_saved_train_multitick_v1/data_q1/"
    row = json.loads(raw[multi+"RESULT.json"])
    pooled = raw[multi+"POOLED_REPORT.json"]
    need(row["passed"] and row["worlds_completed"]==128 and row["TEST_reads"]==0)
    need(row["pooled_report"]==dict(bytes=len(pooled),sha256=sha256(pooled).hexdigest()))
    d = json.loads(raw["e6_train_terminal_hidden_diagnostic_v1/data_q1/RESULT.json"])
    need(d["passed"] and d["TEST_reads"]==0)
    t = targets(d["diagnostic"])
    need(t["total"]["positive_rows"]==row["counts"]["exact"]["baseline_positive_decisions"])
    return dict(previous=PREV,main=HEAD,manifest=oid[MANIFEST],delta_paths=len(paths),verified=len(files),
                bytes=sum(map(len,raw.values())),projected=sum(f["projection_executed"] for f in files),
                joint=audit(json.loads(pooled)),targets=t,replicated_raw_runs=0,adoptions=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
