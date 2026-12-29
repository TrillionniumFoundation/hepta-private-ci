"""Separate observable screening, environment-conditioned policy value and sample-path utility."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .gate import Interval,allows,context,exact_gate,no_information
from .paired import risk
from .model import DEST,RESEARCH,read,need
from .tree import U,draw,fixed_tape,integrate


def measure(diff,den):
    if len(diff)==0:
        return dict(n=0,positive=0,tied=0,negative=0,worst=None,average=None)
    return dict(n=len(diff),positive=int((diff>0).sum()),tied=int((diff==0).sum()),
                negative=int((diff<0).sum()),worst=float(min(diff)/den),
                average=float(sum(diff)/(den*len(diff))))


def bind(base,observed,fees,allowed,w,t,a):
    return context(base[w,:t].tolist(),observed[w,:t].astype(int).tolist(),
                   fees[w,:t+1].tolist(),allowed[w,:t+1].tolist(),
                   int(base[w,t]),int(a),"compact-double-clock-f32-nominal-v1")


def analyze(data, h):
    states,base,proposal,means,outcomes,fees,allowed,dense = data
    observed = (outcomes*(base[:,:,None]==np.arange(1,5))).sum(axis=2)
    lut,z,masses = integrate(states,means,fees,allowed,h)
    tape = fixed_tape(states,outcomes,fees,allowed,h)
    positions = np.indices(lut.shape)
    sel = (lut>=0) & (positions[2]!=base[:,:,None])
    i,t,a = np.nonzero(sel)
    b = base[i,t]
    q = lut[i,t,a]
    p = lut[i,t,b]
    need((p>=0).all() and (q>=0).all(),"invalid root")
    want_hits = np.cumsum(observed[:,::-1],axis=1)[:,::-1].astype(np.int64)
    charge = np.ldexp((fees*(base[:,:,None]==np.arange(1,5))).sum(axis=2),58).astype(np.int64)
    want_fee = np.cumsum(charge[:,::-1],axis=1)[:,::-1]
    need((tape[48].success[p]==want_hits[i,t].astype(object)*U).all()
         and (tape[48].fee[p]==want_fee[i,t]).all(),"incumbent replay")
    den = z.denominator
    gain = z.success[q]-z.success[p]
    cost = z.fee[q]-z.fee[p]
    ea = draw(means[i,t],a)
    eb = draw(means[i,t],b)
    delta = np.rint(100*ea).astype(int)-np.rint(100*eb).astype(int)
    fee_delta = (np.ldexp(draw(fees[i,t],a),58).astype(np.int64)-
                 np.ldexp(draw(fees[i,t],b),58).astype(np.int64)).astype(object)
    instant = delta.astype(object)*(den//100)-fee_delta*(den//U)
    nominal = gain-cost
    stressed = gain-2*cost
    conservative = np.minimum(nominal,stressed)
    guard = np.array([exact_gate(g,c,den) for g,c in zip(gain,cost)])
    np.testing.assert_array_equal(guard,conservative>0)
    need(np.all((np.minimum(z.net()[q],z.net(4)[q])-
                  np.maximum(z.net()[p],z.net(4)[p]))<=2*conservative),"paired endpoints")
    actual = {horizon:(v.net()[q]-v.net()[p]) for horizon,v in tape.items()}
    labels = (("all_alternatives",np.ones(len(i),bool)),("ema_on_incumbent_history",a==proposal[i,t]))
    # All 24 permutations are compatible with each finite history. Future all-hold
    # schedules have nonzero support. These witness bad conditional schedules.
    worst_now = ((12*(a!=0).astype(int)-88*(b!=0).astype(int)).astype(object)*U-
                 100*fee_delta)
    need((worst_now<0).all(),"unexpected safe intervention")
    support = -(b!=0).astype(int).astype(object)*U-fee_delta
    need(not (support>0).any(),"unanticipated positive support")
    out = dict(horizon=h,root_prefixes=24*(49-h),legal_roots=len(z.fee),
               positive_probability_nodes_per_depth=masses)
    for group,mask in labels:
        optimistic = mask & (instant>0)
        held = mask & guard
        unpaired = mask & (z.net(4)[q]>z.net()[p])
        record = dict(opportunities=int(mask.sum()),available_only_accepts=int((mask&(support>0)).sum()),
                      worst_rate_all_future_held=measure(worst_now[mask],100*U),
                      highest_worst_rate_return=float(max(worst_now[mask])/(100*U)),
                      positive_immediate_oracle=measure(nominal[optimistic],den),
                      nominal_oracle_at_double=measure(stressed[mask & (nominal>0)],den),
                      separate_endpoint_accepts=int(unpaired.sum()),
                      paired_expected_nominal=measure(nominal[held],den),
                      paired_expected_worst=measure(conservative[held],den),
                      paired_expected_at_triple=measure((gain-3*cost)[held],den),
                      paired_guard_realized_window=measure(actual[h][held],2*U),
                      paired_guard_realized_to_end=measure(actual[48][held],2*U),
                      positive_realized_now_to_end=measure(actual[48][mask & (actual[1]>0)],2*U),
                      ex_post_best_single_switch_per_prefix=float(sum(
                        max([0]+[int(nominal[j]) for j in indices])
                        for indices in by_prefix(i,t,mask))/(den*24*(49-h))))
        for name,scores,eligible in (("immediate_reversal",nominal,optimistic),
                                     ("realized_reversal",actual[48],mask & (actual[1]>0)),
                                     ("guard_sample_loss",actual[48],held)):
            bad = np.flatnonzero(eligible & (scores<0))
            if not len(bad):
                continue
            k = bad[int(np.argmin(scores[bad]))]
            wid,tick = int(i[k]),int(t[k])
            ident = bind(base,observed,fees,allowed,wid,tick,a[k])
            lo,hi = F(1),F(2)
            tested = Interval(ident,h,lo,hi,F(nominal[k],den),F(stressed[k],den),F(0))
            need(allows(tested,ident,h,lo,hi)==guard[k],"gate mismatch")
            ca,cb = F(float(draw(fees[i,t],a)[k])),F(float(draw(fees[i,t],b)[k]))
            visible = [no_information(ca,cb,bool(b[k]),h,rate) for rate in (lo,hi)]
            need(not allows(Interval(ident,h,lo,hi,*visible,F(0)),ident,h,lo,hi),"support mismatch")
            record[name] = dict(observable_comparison_sha256=ident,
                support_lower=[float(norm) for norm in visible],world=wid,t=tick,base=int(b[k]),proposal=int(a[k]),
                observation_state_sha256=sha256(states[wid,tick].tobytes()).hexdigest(),
                proposal_fee=float(draw(fees[i,t],a)[k]),base_fee=float(draw(fees[i,t],b)[k]),
                expected_now=float(instant[k]/den),expected_h=float(nominal[k]/den),
                expected_h_double=float(stressed[k]/den),expected_h_numerator=str(nominal[k]),
                expected_denominator=str(den), realized_now=float(actual[1][k]/(2*U)),
                realized_h=float(actual[h][k]/(2*U)),realized_to_end=float(actual[48][k]/(2*U)))
        if group=="ema_on_incumbent_history":
            record["paired_guard_shared_tape_risk"] = risk(
                states,means,fees,allowed,h,i[mask],t[mask],a[mask],b[mask],
                nominal[mask],stressed[mask],guard[mask])
        out[group]=record
    # First true disagreements only. After a change, other recorded dense actions are not same-prefix proposals.
    rows = []
    for world in range(24):
        ix = np.flatnonzero(dense[world]!=base[world])
        if not len(ix) or ix[0]+h>48:
            continue
        k = np.flatnonzero((i==world)&(t==ix[0])&(a==dense[world,ix[0]]))
        need(len(k)==1,"first proposal")
        j = k.item()
        rows.append(dict(world=world,t=int(t[j]),proposal=int(a[j]),incumbent=int(b[j]),
                    expected_now=float(instant[j]/den),expected_h=float(nominal[j]/den),
                    lower_on_interval=float(conservative[j]/den),
                    realized_now=float(actual[1][j]/(2*U)),realized_to_end=float(actual[48][j]/(2*U))))
    out["dense_first_disagreements"]=rows
    return out


def by_prefix(i,t,mask):
    pairs = {}
    for k in np.flatnonzero(mask):
        pairs.setdefault((i[k],t[k]),[]).append(k)
    return pairs.values()


def report(root):
    data = read(root)
    d = [analyze(data,h) for h in (2,5,8)]
    intervention = json.loads((RESEARCH/"hcsn_value_review_20261228/intervention.json").read_bytes())
    for old,fresh in zip(intervention["first_interventions"],d[1]["dense_first_disagreements"],strict=True):
        need((fresh["world"],fresh["t"])==(old["world"],old["step"]),"prefix disagreement")
        need(abs(old["realized_delta_vs_compact"]-fresh["realized_to_end"]/1152)<1.e-12,"impact")
    return dict(worlds=24,ticks=48,compact_replay_flips=0,ema_replay_flips=0,
                ema_alternatives_on_compact=int((data[1]!=data[2]).sum()),windows=d)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("trials",type=Path)
    p.add_argument("--check",action="store_true")
    a = p.parse_args()
    blob = json.dumps(report(a.trials),allow_nan=False,indent=1)+"\n"
    if a.check:
        need(blob==(DEST/"review.json").read_text(),"results differ")
        print("Matched finite-horizon, realized and common-prefix controls")
    else:
        print(blob,end="")
