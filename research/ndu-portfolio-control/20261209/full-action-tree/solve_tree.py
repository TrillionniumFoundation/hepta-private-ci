"""Fit, freeze and test the full observable-history optimum and open-loop comparisons."""
import argparse
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path

from tree_model import TreeModel,EPS,canonical,json_table,read,sha,value


LAMBDAS=[F(1,4),F(0),F(1,8),F(1,2)]
CAPS=list(map(F,[".50",".60",".65",".70",".75","1.0"]))


def summary(info):
    return {**{k:v for k,v in info.items() if k!="risk"},
            "R":float(info["risk"]),"risk_rational":str(info["risk"])}


def analysis(model,out):
    assert not out.exists()
    out.mkdir()
    risk_static=[model.risk((i,)*model.N) for i in range(len(model.words))]
    result={}
    for lam in LAMBDAS:
        w,policy=model.bellman(lam)
        table=json_table(policy)
        info=model.describe(table)
        staticW=[model.bellman(lam,fixed=word)[0] for word in model.words]
        best=min(range(len(staticW)),key=staticW.__getitem__)
        assert w<=staticW[best]
        frozen={"complete_empirical_policy_on_observed_nodes":table,"unobserved_history_default":"stop",
                "model_scenario_sha256":model.manifest,"best_static_word_index":best,
                "best_static_word":model.words[best],"lambda":str(lam)}
        (out/f"POLICY-{lam.numerator}-{lam.denominator}.json").write_text(json.dumps(frozen,sort_keys=True)+"\n")
        caps={}
        for cap in CAPS:
            eligible=[i for i,r in enumerate(risk_static) if r+3*EPS<=cap]
            best_feasible=min(eligible,key=staticW.__getitem__) if eligible else None
            admissible=info["risk"]+3*EPS<=cap
            row=dict(full_history_status="unconstrained optimum feasible" if admissible else "risk constraint unresolved",
                     full_history_global_inverse_lower=float(w-EPS),
                     best_feasible_static_word=model.words[best_feasible] if best_feasible is not None else None,
                     static_feasible_with_rounding_margin=len(eligible),
                     best_feasible_static_U=float(1/staticW[best_feasible]) if best_feasible is not None else None)
            if admissible:
                row["full_history_inverse_gap_upper"]=float(2*EPS)
            elif best_feasible is not None:
                row["full_history_inverse_gap_upper"]=float(staticW[best_feasible]-w+2*EPS)
            caps[str(cap)]=row
        result[str(lam)]={"feedback":{**value(w),**summary(info)},"best_static":{**value(staticW[best]),
             "word":model.words[best],"word_index":best,"R":float(risk_static[best])},
             "root_action":policy[()],"actions_on_observed_nodes":dict(Counter(policy.values())),
             "recursive_gain_against_all_static":float(1/w-1/staticW[best]),"caps":caps,
             "all_156_static_inverse_values":[str(x) for x in staticW]}
    cover={"observed_structural_nodes":len(model.cells),"unvisited_structural_nodes":1111-len(model.cells),
           "by_depth":dict(Counter(len(h) for h in model.cells)),"covered_history_content_cells":len(model.edges),
           "risk_all_156_fixed_words":list(map(str,risk_static)),"model_scenario_sha256":model.manifest,
           "profiles":result}
    (out/"RESULT.json").write_text(json.dumps(cover,indent=2)+"\n")
    print(cover["by_depth"],len(model.edges),[(k,r["root_action"],r["feedback"]["U"],r["feedback"]["R"]) for k,r in result.items()])


def transfer(root,fit,out):
    assert not out.exists()
    model=TreeModel(root,"test")
    result={"fit_result_sha256":sha(fit/"RESULT.json"),"test_scenario_sha256":model.manifest,"profiles":{}}
    for lam in LAMBDAS:
        p=fit/f"POLICY-{lam.numerator}-{lam.denominator}.json"
        frozen=read(p)
        table=frozen["complete_empirical_policy_on_observed_nodes"]
        wf,_=model.bellman(lam,training_table=table)
        word=tuple(frozen["best_static_word"])
        ws,_=model.bellman(lam,fixed=word)
        info=model.describe(table)
        static_risk=model.risk((model.index[word],)*model.N)
        result["profiles"][str(lam)]={"policy_file_sha256":sha(p),"feedback":{**value(wf),**summary(info)},
                "frozen_static":{**value(ws),"word":word,"R":float(static_risk)},
                "frozen_feedback_minus_static_U":float(1/wf-1/ws),
                "frozen_static_minus_feedback_R":float(static_risk-info["risk"])}
    out.write_text(json.dumps(result,indent=2)+"\n")
    print([(k,r["frozen_feedback_minus_static_U"],r["frozen_static_minus_feedback_R"]) for k,r in result["profiles"].items()])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["fit","transfer","test-oracle"])
    p.add_argument("root",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--frozen",type=Path)
    a=p.parse_args()
    if a.mode=="transfer":
        transfer(a.root,a.frozen,a.output)
    else:
        analysis(TreeModel(a.root,"fit" if a.mode=="fit" else "test"),a.output)
