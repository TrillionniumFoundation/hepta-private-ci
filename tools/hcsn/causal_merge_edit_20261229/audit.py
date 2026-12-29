"""Offline release checks. Running experiment.py verify also replays all raw operations."""
import json
import numpy as np
import assembly as a
from features import HERE,STEM,PIN,TAGS,VERIFY,Stem,check,examples
from experiment import load_successor


def audit():
    evidence = json.loads((HERE/"EVIDENCE.json").read_bytes())
    check(evidence["pft_commit"]==a.COMMIT and evidence["pft_sources"]==a.PINS and
          evidence["corpus"]==PIN,"source versions")
    x,used,ids,groups,seen,history = examples()
    check(len(np.unique(ids))==1042 and (groups<4).sum()==686 and ((groups==4)&~seen).sum()==80,"support")
    # The direct four-scalar recurrence is a deterministic zero-error baseline for its own target.
    memory = np.zeros((len(x),4))
    baseline = np.zeros(x.shape[:2]+(4,))
    for t in range(x.shape[1]):
        baseline[:,t] = .375*memory
        memory = .75*memory+.25*x[:,t,:4]
    check(np.array_equal(baseline[used],history),"independent compact recurrence")
    for tag,r in zip(TAGS,evidence["sizes"],strict=True):
        model = load_successor(tag)
        parent = Stem.load(STEM/"results"/tag/"weights.npz")
        m = r["merges"]
        dim = r["dimensions"]
        check(tag==r["tag"] and dim["full_features"]==model.d+1,"shape")
        check(np.flatnonzero(np.any(model.head!=parent.head,axis=1)).tolist()==[16,17,18,19]
              and np.array_equal(model.head[:,-1],parent.head[:,-1]),"physical patch")
        check(np.array_equal(model.book,parent.book),"backbone")
        check(dim["ambient_allowed"]==dim["ambient_common"]+dim["ambient_hidden_contrast"]+
              dim["ambient_observable"] and dim["witness"]["first_unrelated"]>.1,"unobserved dimensions")
        check(dim["witness"]["support"]<1e-8 and dim["witness"]["protected"]<1e-8,"null direction")
        piv = r["pivot_indices"]
        check(len(set(piv))==48 and np.bincount(groups[piv]).tolist()==[12]*4,"pivot cohort")
        for name,report in m.items():
            sparse = name=="budget_exact"
            expected = 48 if sparse else 686
            check(report["leaf_ranks"]==([12]*4 if sparse else [24]*4),"leaf ranks")
            check(report["merged"]["rank"]==24 and report["merged"]["original_rows"]==expected,"rank")
            check(report["merged"]["observable_dimensions"]==72 and
                  report["merged"]["remaining_dimensions"]==24,"gauge")
            check((report["strict"]=="accepted")==name.endswith("_exact"),"contract")
            q = report["order"]
            check(q["trees"]==120 and q["sequential"]==24 and q["maximum_weight_error"]<1e-9 and
                  q["maximum_objective_error"]<1e-12,"order")
            e = report["energy"]
            check(abs(e["full_recomputed"]-e["orthogonal"]-e["retained_matrix_residual"])<1e-12,"residual")
            check(report["public_gauge"]["raw_change"]>1e-3 and
                  report["public_gauge"]["center_change"]<1e-10,"gauge transformation")
            check(abs(report["negative"]["contradiction_objective"]-.0625)<1e-10,"contradiction")
        check(m["history_ls"]["energy"]["full_recomputed"]<
              m["history_ls"]["energy"]["sequential_min"],"sequential baseline")
        check(r["bounded"]["actual_step"]<=r["bounded"]["radius"] and
              r["bounded"]["augmented_energy"]<=r["bounded"]["anchor_loss"]+1e-10,"bound")
        p = r["physical"]
        for case in p.values():
            check(case["other_outputs_changed"]==0 and case["bias_changed"]==0,"protected")
            check(abs(case["replay"]["history_contract"]["squared"]-
                      case["repeated"]["history_contract"]["squared"]-
                      case["novel"]["history_contract"]["squared"])<1e-10,"replay subsets")
        result = p["budget_exact"]
        check(result["protected_raw"]["peak"]<1e-6 and result["unrelated_argmax"]>0,"locality")
        print(tag,"rank",m["budget_exact"]["leaf_ranks"],"->",m["budget_exact"]["merged"]["rank"],
              "strict",m["history_ls"]["strict"],"unrelated top changes",
              [p[k]["unrelated_argmax"] for k in ("budget_exact","history_ls","bounded")])


if __name__=="__main__":
    audit()
