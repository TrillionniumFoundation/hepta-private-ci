"""Obtain conditional composition bounds from public, exact historical fractions."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from dec26_audit import HERE,digest,require,tree
from hour_tip import AREA,read
from terminal_audit import NEW,delta,exact


def downward(x):
    return dict(exact=str(x),floor_1e15=int(x*10**15//1),display=float(x))


def support(mean,t,q,miss):
    # miss is weighted by the original mass, including weight 1/128 per world.
    require(0<=miss<=F(127,128))
    residual = max(F(),mean-t[3]/128-2*miss)
    return dict(mean=downward(q[0]+residual),j=downward(q[3]+residual),
                beyond_q46=downward(residual))


def report(repo):
    past = json.loads((HERE/"terminal_audit.json").read_bytes())
    files,h = tree(repo,NEW)
    require(past["main"]==NEW and h==past["manifest"])
    def get(name):
        return json.loads(read(repo,files[(AREA+name+".public.json").encode()][1]))
    probe = get("belief_readout/diagnostic_v1/RESULT")
    b17 = get("belief_readout/BELIEF17_ACTUAL_REVIEW")
    cert = get("finite_planning/constrained_reference_v2/RESULT")
    review = get("finite_planning/target46_actual/INDEPENDENT_ATTAINMENT_REVIEW")
    require(probe["heldout_reads"]==0 and probe["counts"]["complete_Actor_calls"]==5562 and b17["passed"] and cert["passed"] and review["passed"])
    require(cert["exact_global_optimality"] and cert["all_component_constraints_pass_exactly"])
    require(cert["fixed_TRAIN_index"]==0 and F(cert["exact_global_gap"])==0)
    require(F(cert["exact_global_upper"])==F(cert["selected"]["J"]))
    require(cert["policy_scope"]=="randomized observable finite state/history plus exact-fee policies on fixed TRAIN0000 own law")
    require(b17["exact_Bayes_terminal_joint_matches"]==b17["unchanged_calls_marginals"]==
            b17["own_law_FOSD_worlds"]==b17["worlds_checked"]==review["worlds_checked"]==128)
    require(review["changed_worlds"]==["0000"] and review["target_joint_exactly_equals_certified_constrained_optimum"])
    require(probe["analytic_bank_saved_law_side_disagreements"]==0)
    before = probe["arms"]["E6"]["metrics"]
    after = probe["arms"]["analytic_terminal"]
    gain = exact(after["metrics"]["mean"])-exact(before["mean"])
    require(gain==delta(after["improvement"])[0]>0)
    t,q = [delta(review[k+"_improvements"]) for k in ("target","pooled")]
    require(t[-1]==F(cert["improvements"]["J_improvement"])>0 and q[1]==0)
    require(128*q[0]==t[0] and 128*q[2]==t[2]>0)
    elsewhere = 128*gain-t[3]
    limit = elsewhere/256
    require(elsewhere>0 and 0<limit<F(1,20000))
    sensitivity = {str(z):support(gain,t,q,F(z,10**6)) for z in (0,5,10,20,30,35,36,37,40,100)}
    return dict(main=NEW,manifest=h,source=digest(Path(__file__)),conditional_only=True,
                actual_merge_evaluated=False,other_worlds_sum_at_least=downward(elsewhere),
                missed_mass_strictly_below=downward(limit),missed_per_million=sensitivity)


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),sort_keys=True,indent=2))
