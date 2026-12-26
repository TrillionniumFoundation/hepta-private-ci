"""Check published evidence with rational arithmetic. No upstream scripts imported."""
import ast
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import subprocess
import sys

from .milestone24 import HEAD as PREV, ROOT, pin, need, metrics
from . import milestone24

HEAD = "113d455d8a9c2365f1a107788b589d474d428015"
NAME = "MILESTONE_25_PUBLICATION.json"
HERE = Path(__file__).parent
KEYS = ("mean","calls","risk","J")


def records(root):
    def git(*args):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(root),*args])
    need(git("cat-file","commit",HEAD).splitlines()[1]==b"parent "+PREV.encode())
    changed = {}
    for record in git("diff-tree","-r","--no-renames",PREV,HEAD).decode().splitlines():
        _,_,_,oid,mode,path = record.split()
        need(mode in ("M","A") and path.startswith(ROOT))
        changed[path[len(ROOT):]] = oid
    manifest = json.loads(git("cat-file","blob",changed.pop(NAME)))
    need(not manifest["new_scientific_execution_during_publication"])
    need(not manifest["checkpoint_or_individual_TRAIN_inputs_included"])
    need(len(changed)==len(manifest["files"])==68 and
         {r["path"] for r in manifest["files"]}==set(changed))
    seen,py,total = {},0,0
    for row in manifest["files"]:
        k = row["path"]
        need(row["git_blob"]==changed[k])
        raw = git("cat-file","blob",changed[k])
        need(pin(raw)==dict(bytes=row["bytes"],sha256=row["sha256"]))
        total += len(raw)
        if k.endswith(".py"):
            need(pin(raw)==row["original"])
            ast.parse(raw.decode(),filename=k)
            py += 1
        if k.endswith(".json"):
            seen[k] = raw
    need(py==manifest["python_AST_files"]==26)
    def get(suffix):
        body, = (v for k,v in seen.items() if k.endswith("/"+suffix+".json"))
        return json.loads(body)
    return get,dict(entries=len(changed),python=py,bytes=total)


def pareto(rec,known):
    rows = rec["all_classifications"]
    need(len(rows)==887 and rec["original_selected_cell"]==known["selected"]==160)
    columns = rec["counts"]
    counts = Counter()
    eligible = []
    for i,r in enumerate(rows):
        need(r["cell_index"]==i and r["within_predeclared_radius"]==(i<885))
        weak = r["calls_le"] and r["mean_ge"] and r["risk_le"]
        need(weak==r["weak_component_pareto"])
        need((weak and r["J_gt"])==r["component_pareto_and_strict_J"])
        if i<885:
            counts.update({k:int(r[k]) for k in columns})
            if weak and r["J_gt"]:
                eligible.append(i)
    need(counts==columns and eligible==[rec["best_pareto_cell"]]==[1])
    best = rec["best_pareto_saved_metrics"]
    scores = metrics(best)
    need(not rec["new_candidate_produced"] and not rec["adoption_authorized"])
    return dict(counts=counts,word=best["word_start"],exclusive=best["word_end_exclusive"],
                first_scores={k:float(v) for k,v in scores.items()},recalculated_private_curve=False)


def bounds(row,k):
    lo,hi = map(F,row[k])
    need(lo<=hi)
    return lo,hi


def comparison(p,s,h):
    need(p["pairs"]==s["pairs"]==h["pairs"]==1024 and p["worlds"]==s["input_records"]==2048)
    need(not p["production_eligible"] and not s["production_adoption"] and
         not s["current_population_qualification"])
    grouped,mass,width = {},{},{}
    for row in p["rows"]:
        cohort,law,label = row["cohort"],row["law"],row["label"]
        group = cohort,law,label
        need(group not in grouped and not row["population_confidence_interval"])
        need(row["worlds"]==(2048 if cohort=="pooled" else 1024))
        values = {k:bounds(row,k) for k in KEYS}
        need(values["J"]==tuple(values["mean"][i]-values["risk"][1-i]/4-
             values["calls"][1-i]/100 for i in (0,1)))
        grouped[group] = values
        mass[group] = F(row["missing_mass"])
        need(0<mass[group]<F(1,10**26))
        span = (values["mean"][1]-values["mean"][0])/mass[group]
        need(span==width.setdefault(cohort,span))
    need(width["pooled"]==width["ood"]>width["iid"])
    need(len(grouped)==12)
    def index(rows):
        out = {r["cohort"]+"/"+r["law"]:r for r in rows}
        need(len(rows)==len(out)==6)
        return out
    exact = index(s["summaries"])
    displayed = index(h["display_differences"])
    bound_notes = index(h["simultaneous_improvement_bounds"])
    summary = {}
    for name,r in index(p["differences"]).items():
        cohort,law = name.split("/")
        a,b = (grouped[cohort,law,k] for k in ("candidate","e6"))
        oriented,shown = {},{}
        for k in KEYS:
            lo,hi = (a[k][i]-b[k][1-i] for i in (0,1))
            oriented[k] = (lo,hi) if k in ("mean","J") else (-hi,-lo)
            need(oriented[k]==bounds(r["intervals"],k))
            shown[k] = float((lo+hi)/2)
            need(shown[k]==displayed[name]["candidate_minus_parent"][k])
        need(oriented["mean"][1]<0 and oriented["risk"][0]>0 and oriented["calls"][0]>0)
        need(oriented["J"][1]<0 if cohort=="iid" else oriented["J"][0]>0)
        need(not r["empirical_relative_Pareto_and_strict_J_proved"] and
             not r["population_quality_claim"] and not displayed[name]["empirical_Pareto_and_J"])
        sr = exact[name]
        need(sr["independent_observations"]==1024 and not sr["finite_sample_inequalities_pass"])
        lb = {k:F(v) for k,v in sr["lower_bounds"].items()}
        need({k:float(lb[k]) for k in KEYS}==bound_notes[name]["improvement_lower_bounds"])
        need(not bound_notes[name]["all_components_pass"] and lb["calls"]>0 and
             all(lb[k]<0 for k in ("risk","mean","J")))
        # Derive the price interval at which this empirical J difference changes sign.
        # Loss risk penalty stays at one quarter. Prices need not be positive here.
        cuts = [(-u-v/4)/w for u in oriented["mean"] for v in oriented["risk"]
                for w in oriented["calls"]]
        need((min(cuts)>F(1,100)) if cohort=="iid" else max(cuts)<F(1,100))
        summary[name] = dict(candidate_minus_parent=shown,price_mid=float((min(cuts)+max(cuts))/2),
                             price_interval=[str(min(cuts)),str(max(cuts))],
                             lower={k:float(v) for k,v in lb.items()})
    for law in ("independent","learned"):
        for label in ("e6","candidate"):
            iid,ood,pooled = (grouped[g,law,label] for g in ("iid","ood","pooled"))
            mi,mo,mp = (mass[g,law,label] for g in ("iid","ood","pooled"))
            need(2*mp==mi+mo)
            need(pooled["calls"]==tuple((iid["calls"][i]+ood["calls"][i])/2 for i in (0,1)))
            upper = (iid["mean"][1]+ood["mean"][1])/2
            lower = (iid["mean"][0]+ood["mean"][0])/2
            gap = (width["ood"]-width["iid"])*mi/2
            need(pooled["mean"]==(lower-gap,upper))
            # CVaR is an infimum of affine functions of the distribution.
            excess = pooled["risk"][0]-(iid["risk"][1]+ood["risk"][1])/2
            need(excess>0)
            summary["pooled/"+law][label+"_pooling"] = dict(
                mean_lower_extra_width=str(gap),risk_excess_lower=float(excess))
    return summary


def review(root,checkpoint):
    prior = milestone24.review(milestone24.material(root),checkpoint)
    need(prior==json.loads((HERE/"milestone24.json").read_bytes()))
    get,source = records(root)
    actor,hold = get("public_actual_q1/PUBLIC_RESULT"),get("actual_public_v1/PUBLIC_RESULT")
    bound,stats = get("STATISTICAL_BINDING"),get("PAIRED_STATISTICS")
    encoded = json.dumps(bound,sort_keys=True,separators=(",",":")).encode()
    need(bound==stats["binding"] and pin(encoded)["sha256"]==stats["binding_sha256"])
    need(bound["family_size"]==stats["interval_coordinates"]==hold["exact_bound_coordinates"]==3030)
    need(bound["confidence_failure_alpha"]=="1/20")
    need(bound["candidate_bindings"]["candidate"]==prior["rebuilt"]["candidate"]==
         actor["identities"]["candidate"]==hold["candidate_identity"])
    need(actor["passed"] and all(actor["gates"].values()) and not any(actor["zero_counts"].values()))
    need(actor["complete_rows"]==1386 and actor["complete_worlds"]==128)
    before = actor["counters"]
    after = hold["original_scientific_execution"]["counters"]
    for name,count in (("parent",1386),("candidate",1386)):
        need(before[name+"_full_Actor_predict_attempts"]==before[name+"_full_Actor_predict_returns"]==
             count and before[name+"_four_output_words_verified"]==4*count)
    for name,count in (("e6",14887),("candidate",10497)):
        need(after[name+"_full_Actor_predict_attempts"]==after[name+"_full_Actor_predict_returns"]==count)
    need(hold["passed"] and not hold["candidate_changed_after_TEST"] and not hold["production_adoption"])
    need(after["complete_conditional_PMFs"]==after["conditional_PMF_attempts"]==hold["PMFs"]==8192)
    need(after["fresh_worlds_complete"]==hold["worlds"]==2048 and hold["confirmation_status"]=="INCONCLUSIVE")
    return dict(source=source,head=HEAD,candidate=hold["candidate_identity"],train_calls=2772,
                holdout_calls=25384,paired_units=1024,pmfs=8192,interval_coordinates=3030,
                numerical_claims_only=True,raw_samples_available=False,adoption=False,
                training=pareto(get("RESULT"),prior),
                test=comparison(get("EMPIRICAL_POOLED_ENCLOSURES"),stats,hold))


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1]),Path(sys.argv[2]).read_bytes()),indent=2,sort_keys=True))
