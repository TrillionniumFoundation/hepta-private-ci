"""Read the public 48-world diagnostic summaries; change only one scoring coefficient at a time."""
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys

from prefix import HERE,require

BASE = "research/wsp_continuation_20261226_e044/"
CANDIDATES = ["offset_eta_0","offset_eta_1","offset_eta_original_train"]


def projected(f):
    return {"exact":str(f),"display":float(f)}


def review(root):
    manifest = json.loads((HERE/"main_files20.json").read_text())
    volume = 0
    for file,h in manifest.items():
        b = (root/file).read_bytes()
        require(sha1(b"blob %d\0"%len(b)+b).hexdigest()==h,"Git object")
        volume += len(b)
    registered = root/BASE/"registered_p641_runtime_v1"
    source = json.loads((registered/"SOURCE_MANIFEST.json").read_bytes())
    ordered = [*source["source_files"].values(),source["kernel_source"]]
    for v in ordered:
        files = list(registered.rglob(Path(v["path"]).name))
        require(len(files)==1,"source name")
        raw = files[0].read_bytes()
        require(sha256(raw).hexdigest()==v["sha256"] and len(raw)==v["bytes"],"source pin")
    require(source["old_source_mutations"]==source["qualification_executions"]==0,"preparation only")
    folder = root/BASE/"terminal_offset_development_v7"
    read = lambda p:json.loads((folder/p).read_bytes())
    run = read("result/RESULT.json")
    audit = read("physical_independent_audit/RESULT.json")
    verify = read("result/independent_pmf/terminal48_pmf_audit_q1.json")
    require(run["protocol"]==audit["experiment_protocol"] and audit["status"]=="PASS"
            and run["completed"] and verify["passed"],"reports")
    require(run["new_public_draws"]==run["new_fits"]==run["checkpoint_edits"]==0 and
            not run["production_adoption"] and not run["generalization_claim"],"scope")
    require(verify["world_PMFs_checked"]==192 and verify["pooled_PMFs_checked"]==8,"payoffs")
    require(run["counts"]["original_Actor_calls"]==audit["counts"]["original_decoder_and_masked_argmax_checks"]==24760
            and run["counts"]["offset_program_evaluations"]==audit["counts"]["offset_and_pair_order_checks"]==74280,
            "coverage")
    out = dict(objects=len(manifest),bytes=volume,adapter_and_source_pins=len(ordered),
               original=run["counts"],physical=audit["counts"],cohorts={})
    for cohort in ("train","selection"):
        c = run["cohorts"][cohort]
        d = audit["cohorts"][cohort]
        metrics = {}
        require(c["original_structural_counts"]==d["structural"],"physical words")
        require(verify["cohorts"][cohort]["all_three_calls_nondecreasing_per_world"],"calls")
        for name in ["e6",*CANDIDATES]:
            fields = verify["cohorts"][cohort][name]
            nums = {k:F(v) for k,v in fields.items()}
            require(all(F(c["pooled_metrics"][name][k])==v for k,v in nums.items()),"cross record")
            require(nums["J"]==nums["mean"]-nums["cvar"]/4-nums["calls"]/100,"exact objective")
            metrics[name] = nums
        deltas = {}
        for name in CANDIDATES:
            s = c["effects"][name]
            require(all(s["counts"][k]==v for k,v in d["effects"][name].items())
                    and s["root_changes"]==d["roots"][name],"decision counts")
            diff = {k:v-metrics["e6"][k] for k,v in metrics[name].items()}
            mean,tail,extra = (diff[k] for k in ("mean","cvar","calls"))
            require(mean<=0 and tail<=0 and extra>=0,"coordinate signs")
            free = mean-tail/4
            if cohort=="selection":
                require(free<=0,"selection even if calls free")
            cut_risk = (mean-extra/100)/tail if tail else None
            cut_call = free/extra if extra else None
            if cut_risk is not None:
                require(mean-cut_risk*tail-extra/100==0,"risk cut")
            if cut_call is not None:
                require(mean-tail/4-cut_call*extra==0,"call cut")
            deltas[name] = dict(physical=s["counts"]["physical_full_action_changes"],root=s["root_changes"],
                                positive_original=s["counts"]["changes_at_original_positive_occupancy"],
                                positive_candidate=s["counts"]["changes_at_candidate_positive_occupancy"],
                                delta={k:projected(v) for k,v in diff.items()},
                                if_free=projected(free),risk_cut=None if not tail else projected(cut_risk),
                                call_cut=None if not extra else projected(cut_call))
        out["cohorts"][cohort] = deltas
    return out


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1])),indent=2,sort_keys=True))
