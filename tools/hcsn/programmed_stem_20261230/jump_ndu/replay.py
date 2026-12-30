"""Run all prescribed qualifications and emit only derived numeric enclosures."""
from hashlib import sha256
from itertools import groupby
from pathlib import Path
import json
import sys
sys.dont_write_bytecode=True
from checks import alternatives,bias,box,ceiling,domain,floor,grid,histories,readiness,visibility
from kernel import C,I,P,PROFILES,ZERO,F,check,induced_bounds,run_grid,sup_bounds
from path_enclosure import reference

HERE=Path(__file__).resolve().parent
SOURCE=("https://github.com/TrillionniumFoundation/hepta-private-ci/blob/"
        "2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/research/ndu_portfolio_continuation_20261229/"
        "finite_state_jump_ndu_v1/FINITE_STATE_JUMP_NDU_THEOREM_V2_ZH.md")
DIGEST="c7e4a7ba7e073af1f0f460e1cf3eafcf9d24cbb051e4a8e89928181193c0416e"


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def report(value,e,policy,res,gap):
    return dict(values=[box(I(x-e,x+e)) for x in value],
                numerical_error_upper=ceiling(e),
                max_real_residual_upper=ceiling(res),
                min_action_gap_rate_lower=floor(gap),
                ready_runs_in_increasing_remaining_time=[
                    [a[1],len(list(rows))] for a,rows in groupby(policy)])


def run(source=None):
    if source is not None:
        check(digest(source)==DIGEST,"unrecognized source")
    pins={k:digest(HERE/k) for k in ("PROTOCOL_ZH.md","kernel.py","checks.py","path_enclosure.py","replay.py","../stem.py")}
    check(pins["PROTOCOL_ZH.md"]=="5ff693f9e653c795362f7b37408428f436de1649ec8d12c7a4ca6de5b93bfe5c")
    y,a,parts,sw=reference()
    rows=[]
    previous=None
    for j in range(10):
        n=2**(j+1)
        dt=F(2,n)
        alpha=1/(1+P.kappa*dt)
        v,e,policy,r,g=run_grid(n)
        diff=sup_bounds(induced_bounds(v,e,y,a))
        theory=C["C"]*dt*dt*(1-alpha**n)/(1-alpha)
        check(ZERO<diff.lo<=diff.hi<=theory)
        record=dict(step=str(dt),N=n,original=report(v,e,policy,r,g),
                    discrete_versus_ode=box(diff),theorem_6_upper=ceiling(theory))
        if previous is not None:
            record["coarser_over_current_error"]=box(I(previous.lo/diff.hi,previous.hi/diff.lo))
        previous=diff
        for mode in PROFILES[1:]:
            w,b,candidate,res,gap=run_grid(n,mode)
            sub=report(w,b,candidate,res,gap)
            sub["self_valued_minus_original"]=list(map(box,induced_bounds(w,b,v,e)))
            nflip=sum(i!=j for i,j in zip(policy,candidate,strict=True))
            sub["ready_action_changes"]=nflip
            z,err,applied,_,_=run_grid(n,"exact",candidate)
            check(candidate==applied)
            losses=induced_bounds(v,e,z,err)
            if nflip==0:
                check(v==z)
                losses=[I(ZERO,ZERO)]*2
            else:
                check(all(q.lo>=0 for q in losses))
            sub["policy_loss_under_original"]=list(map(box,losses))
            sub["policy_replay_error_upper"]=ceiling(err)
            record[mode]=sub
        rows.append(record)
    return dict(source=SOURCE,source_sha256=DIGEST,inputs=pins,domain=domain(),
                constants_upper={k:ceiling(t) for k,t in C.items()},
                controlled_example=readiness(),closed_grid=grid(),one_step=alternatives(),history=histories(),
                visibility=visibility(),approximation_bias=bias(),convergence=rows,
                ode=dict(reference_step="1/2048",steps=4096,total_time=2,
                         radii_upper={k:ceiling(t) for k,t in zip(
                             ("trapezoid_defect","max_switch","curvature","path_offset"),parts)},
                         total_radius_upper=ceiling(a),switch_chords_zero_based=sw,
                         values=[box(I(t-a,t+a)) for t in y]))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
