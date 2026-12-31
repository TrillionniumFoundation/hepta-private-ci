"""Recount saved decisions only; no model, filter, optimization or new samples."""
import gzip, hashlib, json, math, time, uuid, zipfile
from collections import defaultdict
from datetime import datetime, timezone
from fractions import Fraction as F
from pathlib import Path
def pred(x):
    assert math.isfinite(x)
    return 1 if x>0 else -1
def main():
    start,cpu=time.perf_counter(),time.process_time()
    base=Path(__file__).parent
    raw=(base/"POSTERIOR_VALIDATION_V1.zip").read_bytes()
    sha=hashlib.sha256(raw).hexdigest()
    assert sha=="72f2f01c5d18858c06842d2cd09d59d456af14c2beca1b7d7be5e138efaf395c"
    with zipfile.ZipFile(base/"POSTERIOR_VALIDATION_V1.zip") as z:
        data=json.loads(z.read("results/science/RESULTS.json"))
        eraw=gzip.decompress(z.read("results/science/EPISODES.jsonl.gz"))
        rows=[json.loads(r) for r in eraw.splitlines()]
        fields=z.read("results/science/FROZEN_FIELDS.npz")
        assert z.read("results/INPUT_FIELDS.npz")==fields
    assert hashlib.sha256(fields).hexdigest()=="b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"
    assert len(rows)==data["completed_episodes"]==1536
    assert data["source_commit"]=="93a45fc0561cd4c958dfc37cf56e2a69123aa64d"
    assert data["source_unchanged"] and data["field_unchanged"] and data["field_selection"] is False
    assert data["lp_calls"]==data["optimizer_calls"]==data["calibration_calls"]==0
    assert len({r["row_id"] for r in rows})==1536
    groups=defaultdict(list)
    for r in rows:
        assert r["seed"]==67010000+100000*r["scenario_index"]+r["pair"]
        assert 0<=r["pair"]<128 and r["mirror"] in (-1,1) and r["label"] in (-1,1)
        assert r["core_calls"]==2*len(r["observations"])+4
        groups[r["scenario"]].append(r)
    assert len(groups)==6 and sum(r["core_calls"] for r in rows)==251904
    methods_checked=comparisons_checked=pairs_checked=0
    primary={}
    for family,rs in groups.items():
        s=data["summaries"][family]
        assert len(rs)==s["episodes"]==256 and s["independent_pairs"]==128
        pairs=defaultdict(list)
        for r in rs: pairs[r["pair"]].append(r)
        assert set(pairs)==set(range(128))
        for pair in pairs.values():
            assert len(pair)==2
            a,b=sorted(pair,key=lambda r:-r["mirror"])
            assert (a["mirror"],b["mirror"])==(1,-1) and a["label"]==-b["label"]
            for k in ("observations","latent_evaluation_path"):
                assert a[k].translate(str.maketrans("+-","-+"))==b[k]
            pairs_checked+=1
        correctness={m:[pred(r["scores"][m])==r["label"] for r in rs] for m in s["methods"]}
        assert all(set(r["scores"])==set(correctness) for r in rs)
        for m,v in correctness.items():
            saved=s["methods"][m]
            assert saved["correct"]==sum(v) and F(saved["accuracy"])==F(sum(v),256)
            assert saved["zero_scores"]==sum(r["scores"][m]==0 for r in rs)
            methods_checked+=1
        for name,saved in s["comparisons"].items():
            new,old=name.split("__vs__")
            a,b=correctness[new],correctness[old]
            counts={"repairs":sum(x and not y for x,y in zip(a,b)),
                    "regressions":sum(y and not x for x,y in zip(a,b)),
                    "both_correct":sum(x and y for x,y in zip(a,b)),
                    "both_wrong":sum(not x and not y for x,y in zip(a,b))}
            assert all(saved[k]==v for k,v in counts.items()) and sum(counts.values())==256
            assert F(saved["mean_accuracy_change"])==F(counts["repairs"]-counts["regressions"],256)
            paired=[sum((pred(r["scores"][new])==r["label"])-(pred(r["scores"][old])==r["label"]) for r in pairs[j])/2 for j in range(128)]
            assert saved["paired_accuracy_change"]==paired
            comparisons_checked+=1
        primary[family]={}
        for m in ("hcsn","ewma"):
            c=s["comparisons"][m+"_posterior__vs__"+m+"_parent"]
            delta=F(c["mean_accuracy_change"])
            threshold=F(1,20) if family in ("static_iid","static_long_shift") else -F(1,50)
            a=data["task_admission"][m]
            assert F(a["changes"][family])==delta and a["gates"][family] is (delta>=threshold)
            primary[family][m]={"change_fraction":str(delta),"repairs":c["repairs"],"regressions":c["regressions"],"gate":delta>=threshold}
    assert pairs_checked==768
    for m in ("hcsn","ewma"):
        a=data["task_admission"][m]
        assert [f for f,v in primary.items() if not v[m]["gate"]]==["markov_high_hazard"]
        assert a["finite_panel_budget_pass"] is False and a["deployment_adopted"] is False
    out={"schema":"hepta.hcsn.posterior-validation.root-saved-statistics.v1",
         "execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
         "archive_sha256":sha,"episodes_uncompressed_sha256":hashlib.sha256(eraw).hexdigest(),
         "review_source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         "accepted":True,"checks":{"archive_and_field_identity":True,"1536_records_768_mirror_pairs":True,
         "all_method_counts":True,"all_paired_comparisons":True,"12_frozen_family_gates":True,"failed_adoptions_retained":True},
         "method_counts_recomputed":methods_checked,"comparisons_recomputed":comparisons_checked,
         "paired_differences_recomputed":comparisons_checked*128,"primary":primary,
         "new_core_calls":0,"new_filter_calls":0,"new_optimization_calls":0,"new_samples":0,
         "scope":"Saved-score statistics only; no feature, score, posterior, bootstrap or input-generator reconstruction.",
         "wall_seconds":time.perf_counter()-start,"cpu_seconds":time.process_time()-cpu}
    (base/"ROOT_SAVED_STATISTICS_REVIEW.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(out))
if __name__=="__main__": main()
