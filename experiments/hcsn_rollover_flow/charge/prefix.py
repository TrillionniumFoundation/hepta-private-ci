"""All signed integer prefixes certify two-step return after a primed charge read."""
import argparse
from fractions import Fraction as Q
import json
from math import ceil
from pathlib import Path

import numpy as np

from charge import bound as C, restart_bound as J, return_bound as RT
from graded.refine import decimal
from implicit import finite as F, tube as T
from implicit.certify import bern
from onset.margin import rounded

ROOT=Path(__file__).resolve().parent
FILE=ROOT/"prefix.json"
STORED=ROOT.parent/"onset"/"margin.json"
TASKS=(("av",540,4),("har",2947,6),("digits",360,10))
Z,H=Q(".00535"),Q(".00188")
SUFFIX=200
FLOOR=Q(".002")


def upper(z):
    return decimal(z,places=22)


def lower(z):
    return decimal(z,True,22)


def constants(row):
    x,w=row["x_units"],row["w_units"]
    assert C.N==1024 and C.RATE==2**27 and C.ERR==Q(32,2*C.RATE)
    assert 0<2*x*w<2**63
    err=(x+w)*C.ERR/C.RATE+C.ERR**2
    alpha=Q(*row["scale_ratio"])*Q(50,17)
    amin,amax=alpha-C.SCALE_ERR,alpha+C.SCALE_ERR
    overhead=J.OFFSET+C.N*C.LOCAL
    assert amin>0 and overhead==Q("1.0243e-8")
    # If an integer dot-prefix exceeds this threshold, the actual charge
    # at the same position is at least FLOOR, with worst-case errors.
    threshold=ceil(C.RATE**2*(err+(FLOOR+overhead)/amin))
    assert amin*(Q(threshold,C.RATE**2)-err)-overhead>=FLOOR
    return amin,amax,err,overhead,threshold


def scan(data,row,shape):
    # Regenerate the same frozen features, trained coefficients, and sample order.
    from charge.replay import design
    task,n,classes=shape
    z,w,_,scale,ref=design(data,task)
    for key in ("task","rows","x_units","w_units","grid_margin"):
        assert ref[key]==row[key]
    lo,hi,_,_,threshold=constants(row)
    assert lo<=Q(float(scale))<=hi
    p,x=rounded(z)
    q,u=rounded(w.T)
    assert p.shape==(n,C.N) and q.shape==(classes,C.N)
    assert x==row["x_units"] and u==row["w_units"] and 2*x*u<2**63
    # Cauchy-Schwarz bounds even the sum of absolute integer products by x*u.
    # This covers products, all prefixes, and the two-class differences.
    peak=0
    scores=np.empty((n,classes),dtype=np.int64)
    tails=np.empty_like(scores)
    for j,col in enumerate(q):
        sums=np.cumsum(p*col,axis=1,dtype=np.int64)
        peak=max(peak,int(abs(sums).max()))
        scores[:,j]=sums[:,-1]
        tails[:,j]=sums[:,-(SUFFIX+1):].min(axis=1)
    ordered=np.sort(scores,axis=1)
    assert int((ordered[:,-1]-ordered[:,-2]).min())==row["grid_margin"]
    win=scores.argmax(1)
    np.testing.assert_array_equal(win,(z@w).argmax(1))
    winning=tails[np.arange(n),win]
    return dict(task=task,rows=n,classes=classes,prefixes=n*classes*C.N,
                max_abs_prefix=str(peak),max_winner_suffix_min=str(int(winning.max())),
                winner_suffix_hits=int(np.count_nonzero(winning>=threshold)))


def interval(row,record,shape):
    task,n,classes=shape
    assert (record["task"],record["rows"],record["classes"])==shape
    assert task==row["task"] and n==row["rows"]
    assert record["prefixes"]==n*classes*C.N
    amin,amax,err,cost,threshold=constants(row)
    peak=int(record["max_abs_prefix"])
    witness=int(record["max_winner_suffix_min"])
    assert threshold<=witness<=peak<=row["x_units"]*row["w_units"]
    assert 1<=record["winner_suffix_hits"]<=n
    size=amax*(Q(peak,C.RATE**2)+err)+cost
    winner=amin*(Q(witness,C.RATE**2)-err)-cost
    assert FLOOR<=winner<=size<Z
    return dict(task=task,prefix_upper=upper(size),prefix_rounding=upper(err),
                required_grid_prefix=str(threshold),winner_best_floor=lower(winner))


def dynamics(broad):
    # The broad restart certificate already supplies the effective charge and
    # slow residuals. It also establishes global existence of each local solve.
    assert Q(broad["primer_charge"])<Z and T.REST_H<H<C.H
    assert C.DT==Q(".45") and C.BETA==Q(1,3) and C.EPS==Q(".0135")
    assert C.SLOW==Q("1e-11") and T.NU==C.EPS/(1+C.B)
    peak=C.DT*Z
    fast=peak+C.BETA*H
    assert fast<J.WINDOW
    slopes=[y for _,_,_,dr in C.pieces(J.WINDOW) for y in bern(dr)]
    assert max(slopes)<0 and 1+C.B-C.B*C.BETA*min(slopes)<2
    left=RT.R(-peak+C.BETA*H)
    right=-RT.R(peak-C.BETA*H)
    margin=C.B*(H-max(left,right))-(1+C.B)*C.SLOW/2
    assert min(left,right)>0 and margin>Q("2.94e-7")
    # Use monotonic endpoint values on the actual small interval, not a
    # Bernstein overestimate over the entire adjacent grid cells.
    end_m=peak+C.BETA*H/2+C.A*C.RAW/C.SLOPE_MIN
    assert end_m<J.WINDOW
    risk=max(RT.R(-end_m),-RT.R(end_m))
    end_s=peak+C.DT*C.RAW/C.SLOPE_MIN
    end_g=H+T.NU*(risk+H)+C.SLOW
    assert end_s<Q(".002407501") and end_g<Q(".00194296")
    # There is enough slack even to check the box on the estimate, adding
    # a second observation error allowance before selecting the short reset.
    common,eta,es=RT.shared()
    mode,=(m for m in RT.MODES if m.n==2)
    reset=RT.certify(mode,eta,es)
    assert Q(broad["observer"]["slow_estimate"])<RT.OBS and C.SENSOR<RT.OBS
    assert Q(common["observer_upper"])<RT.OBS
    assert end_s+2*RT.OBS<mode.s and end_g+2*RT.OBS<mode.g
    assert Q(reset["peak_drive"])<Q(".53") and Q(reset["quiet_norm"])<T.REST_S
    return dict(charge=str(Z),peak=upper(peak),fast=upper(fast),slow=str(H),
                positive_r=upper(left),abs_negative_r=upper(right),invariance_margin=lower(margin),
                terminal_mid=upper(end_m),terminal_risk=upper(risk),terminal_s=upper(end_s),
                terminal_abs_g=upper(end_g),ticks=mode.n,reset_drive=reset["peak_drive"],
                reset_norm=reset["quiet_norm"])


def obstruction():
    # Actual winner with Q_j>=FLOOR at each j=N-200,...,N.
    m=C.DT*FLOOR-C.BETA*H
    assert 0<m<J.WINDOW
    loss=-RT.R(m)
    rho=1-T.NU
    before=(1-rho**SUFFIX)*(loss-C.SLOW/T.NU)-rho**SUFFIX*H
    # Controlled terminal projection has a positive midpoint, so r<=r(0).
    assert C.DT*FLOOR-C.BETA*H/2-C.A*C.RAW/C.SLOPE_MIN>0
    after=rho*before-C.SLOW
    fast_min=C.DT*FLOOR-C.DT*C.RAW/C.SLOPE_MIN
    # A hypothetical single transition reaching the quiet ellipse would have
    # positive midpoint even allowing arbitrary favorable output errors.
    assert fast_min>T.REST_S+F.LOCAL
    assert (Q(".003")+T.REST_S+F.LOCAL)/2<J.WINDOW
    forced=rho*after-F.LOCAL
    assert before>after>forced>Q(".000131")>T.REST_H
    return dict(winner_prefix_floor=str(FLOOR),first_prefix=C.N-SUFFIX,
                last_prefix=C.N,midpoint_floor=lower(m),risk_deficit=lower(loss),
                slow_deficit_before_tail=lower(before),slow_deficit_after_tail=lower(after),
                fast_after_tail_lower=lower(fast_min),slow_deficit_at_attempt=lower(forced),
                quiet_slow_projection=str(T.REST_H))


def verify(records,rows,full):
    assert sum(v["prefixes"] for v in records)==24004608
    tasks=[interval(row,item,shape) for row,item,shape in zip(rows,records,TASKS,strict=True)]
    base=J.verify(full)
    assert base["quantized"]["bits"]==19 and J.SEAM==Q("1e-5")
    assert all(Q(item["remaining_gap"])>J.SEAM for item in base["quantized"]["tasks"])
    diag=dynamics(base["restart"])
    lower_bound=obstruction()
    count=sum(v["winner_suffix_hits"] for v in records)
    ticks=1+C.N+1+diag["ticks"]+base["cycle"]["reset_ticks"]
    assert ticks==1095
    return dict(grid=records,task_bounds=tasks,certificate=diag,one_step_exclusion=lower_bound,
                excluded_rows=count,physical_ticks_excluding_hold=ticks,
                ticks_with_erase_preread=ticks+1)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Use Python without -O")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("data",nargs="?",help="HCSN10 root to regenerate signed integer prefixes")
    p.add_argument("--full",action="store_true",help="also rerun phase and long-reset enclosures")
    p.add_argument("--write",action="store_true",help="update archive after recomputing all prefixes")
    args=p.parse_args()
    if args.write and not args.data:
        p.error("--write requires data")
    rows=json.loads(STORED.read_text())
    if args.data:
        records=[scan(args.data,row,shape) for row,shape in zip(rows,TASKS,strict=True)]
    else:
        records=json.loads(FILE.read_text())["grid"]
    result=verify(records,rows,args.full)
    if args.write:
        FILE.write_text(json.dumps(result,indent=2)+"\n")
    assert json.loads(FILE.read_text())==result
    print(json.dumps(result,indent=2))
