"""Independent arithmetic for concurrent E6 results. No fresh policy execution."""
from pathlib import Path
import json
import sys

from scan82 import check,HERE,read


def quality(v):
    a,b,c = v["mean"],v["risk_reduction"],v["calls_reduction"]
    check(abs(v["J"]-a-.25*b-.01*c)<1e-12)


def calculate(inputs):
    def record(suffix):
        items = [v for k,v in inputs.items() if k.endswith("/"+suffix)]
        check(len(items)==1)
        return items[0]

    table = {}
    for group in ("ball","unconstrained"):
        data = record(group+"/solve_v1/RESULT.public.json")
        check(data["completed"] and not data["heldout_reads"] and not data["production_writes"])
        for name,row in data["methods"].items():
            v = row["stored_delta_objective"]
            check(abs(sum(v[k] for k in ["protection_MSE","ridge_penalty","target_MSE"])-v["total"])<1e-14)
            check(row["within_stored_L2_budget"]==(group=="ball"))
            check(not row["post_gate_passed"])
            table[name] = [v["total"],row["target_actions_fixed"],row["protected_action_failures"]]
    train,actual = [record("full_mlp_baseline/"+q+"/RESULT.public.json") for q in ("train_v1","actual_v1")]
    for r in (train,actual):
        check(r["completed"] and not r["production_adoption"] and r["heldout_reads"]==0)
    study = train["methods"]["full_mlp_adam_1024"]
    check(study["steps"]==1024 and study["changed_F64_words"]==4324 and study["within_L2_one"])
    arm = actual["arms"]["full_mlp_adam_1024"]
    check(arm["protection_action_failures"]==21 and arm["target_action_failures"]==0)
    check(actual["counts"]["complete_world_PMFs"]==256)
    full = {k:v["display"] for k,v in arm["improvement_vs_E6"].items()}
    quality(full)
    check(max(full.values())<0)
    source = record("composition_counterexample/RESULT.public.json")
    report = record("composition_counterexample/POSTHOC_SUMMARY.public.json")
    delta = source["improvements_display"]
    for x in delta.values():
        quality(x)
    norm = source["stored_delta_L2_display"]
    sizes = source["changed_F64_words"]
    check(sizes["Q46"]+sizes["B17"]==sizes["composed"]==63)
    check(abs(norm["Q46"]**2+norm["B17"]**2-norm["composed"]**2)<1e-12 and norm["composed"]<1)
    check(not source["production_adoption"] and not report["four_metric_TRAIN_quality_condition_passed"])
    watch = source["actual_action_changes"]
    check(len(watch)==report["union_support_action_changes"]==34)
    check(sum(x["candidate_reached"] for x in watch)==report["candidate_actual_positive_support_action_changes"]==33)
    check(len(source["unexpected_action_changes"])==report["additional_union_action_changes"]==26)
    check(len(source["worlds_with_nonzero_joint_PMF_interaction"])==report["worlds_with_nonzero_joint_PMF_interaction"]==23)
    check(sorted(source["worlds_with_any_composed_metric_regression"])==sorted(x["world"] for x in report["regressions_by_world"]))
    for row in report["regressions_by_world"]:
        q = row["improvement_display"]
        quality(q)
        check(sorted(row["negative_improvements"])==sorted(k for k,v in q.items() if v<0))
    left,right,together = [delta[k] for k in ("Q46","B17","composed")]
    interaction = {k:v-left[k]-right[k] for k,v in together.items()}
    observed = report["factorial_raw_metric_interaction_display"]
    for k,v in interaction.items():
        key = k.removesuffix("_reduction")
        check(abs(observed[key]-(-v if key!=k else v))<1e-12)
    quality(interaction)
    check(left["mean"]>0 and right["mean"]>0 and together["mean"]<0 and together["J"]>0)
    return dict(mlp=full,quadratic=table,single=[left,right],composed=together,interaction=interaction,
                regressions=len(report["regressions_by_world"]),production=False)


def material(root):
    pins = json.loads((HERE/"main195.json").read_bytes())
    data = {}
    head = pins["base"]
    for h,parents,when in pins["commits"]:
        check(parents==[head])
        head = h
    check(head==pins["head"] and len(pins["tree_delta"])==79)
    n = 0
    for file,status,h in pins["tree_delta"]:
        check(".." not in Path(file).parts and not Path(file).is_absolute())
        if file in pins["records"]:
            data[file] = json.loads(read(root/file,h))
        elif file.endswith(".md") and status!="removed":
            read(root/file,h)
            n += 1
    check(n==11 and len(data)==6)
    return data


if __name__=="__main__":
    print(json.dumps(calculate(material(Path(sys.argv[1]))),separators=(",",":"),sort_keys=True))
