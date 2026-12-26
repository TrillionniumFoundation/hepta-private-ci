from hashlib import sha256

import numpy as np

from ..direct_bids.replay import prices
from ..direct_bitstar.protocol import Position
from ..direct_cache.wire import Prior
from ..direct_line.dyadic import prepare
from ..direct_moments.replay import delta,tick
from ..direct_schur.exact import loss
from ..direct_shards.scoring import metrics
from ..direct_shrink.schedule import roster
from ..direct_stream.protocol import start
from ..model import check
from ..direct_plane.plane import guarded,installed
from ..direct_plane.wire import install,single
from .codec import OVERHEAD,improved
from .wire import EXTRA,KINDS,projected_reply,upstream


STAGES = ("predict","history","price","opening","prepare","project","single","plane","refined_guard","install","audit","residual_codec")


def overall(records):
    return metrics(*(np.concatenate(items) for items in zip(*records,strict=True)))


def replay(waves,kind,tighten,original=None):
    state = Position(0)
    previous = [None]*8
    w = start().astype(float)
    history = [[] for _ in range(8)]
    results,predictions,clocks = [],[],[]
    balance = 0
    for seq,blocks in enumerate(waves,1):
        ticks = [tick()]
        design = [np.c_[np.ones(len(x)),x] for x,_,_ in blocks]
        answers = np.concatenate([np.clip(a@w,0.,1.) for a in design])
        signature = sha256(answers.astype("<f8").tobytes()).hexdigest()
        ticks.append(tick())
        # No label of the current wave has entered an answer.
        y,ids = (np.concatenate(v) for v in zip(*(r[1:] for r in blocks),strict=True))
        predictions.append((answers,y,ids))
        for i,(_,labels,_) in enumerate(blocks):
            history[i].append((design[i],labels.astype(float)))
        rows = [tuple(np.concatenate(v) for v in zip(*items,strict=True)) for items in history]
        ticks.append(tick())
        quotes,_ = prices(blocks)
        ticks.append(tick())
        root = state.root
        h,v,z,active,fine,direction,cost,nxt,nominal = upstream(rows,quotes,seq,state,previous,kind)
        ticks.append(tick())
        inputs = [prepare(*rows[i]) for i in roster(root)]
        ticks.append(tick())
        center,radius,precise,error,cost["reply"],work = projected_reply(inputs,v,z,active,fine,seq)
        ticks.append(tick())
        old = single(h,v,center,radius)
        ticks.append(tick())
        if active:
            choice,proposal,reason,bounds = guarded(h,v,z,old,center,radius)
        else:
            reason = "single"
            choice,proposal,bounds = (*old,0.),None,None
        ticks.append(tick())
        detailed = improved(h,v,z,old,proposal,bounds,precise,error) if fine else bounds
        changed = bool(detailed is not None and detailed[1]<0 and reason!="accepted")
        if changed and tighten:
            choice = proposal
        ticks.append(tick())
        w,account = install(v,z,choice,active,nxt,seq)
        cost.update(account)
        state = nxt
        previous = [Prior(seq,direction) for i in range(8)]
        ticks.append(tick())
        credit = sum(quotes)-quotes[root]
        fee = cost.total()
        balance += credit-fee
        check(fee<=nominal and balance>=state.balance>=0,"actual allowance")
        if original:
            earlier = original["waves"][seq-1]
            check(fee==earlier["fee"]+int(fine)*OVERHEAD and active==earlier["active"],"prior bill")
            check((earlier["reason"],earlier["nominal"])==(reason,nominal),"unchanged coarse test")
        reference = installed(v,z,(*old,0.))
        base = loss(inputs,reference)
        actual = loss(inputs,w)-base
        check(actual<=0 and (actual<0)==(reason=="accepted" or tighten and changed),"installed loss")
        candidate = loss(inputs,installed(v,z,proposal))-base if proposal is not None else None
        if bounds:
            check(bounds[0]<=detailed[0]<=candidate<=detailed[1]<=bounds[1],"certificate")
        if original:
            check((None if candidate is None else float(candidate))==earlier["candidate"],"same proposal")
            check((None if bounds is None else list(map(float,bounds)))==earlier["bounds"],"same enclosure")
            if not (changed and tighten):
                check(sha256(w.astype("<f8").tobytes()).hexdigest()==earlier["model"],"prior update")
        results.append(dict(root=root,credit=credit,nominal=nominal,balance=balance,fee=fee,bill=dict(cost),
                            active=active,fine=fine,reason=reason,new=changed and tighten,
                            precise=None if detailed is None else list(map(float,detailed)),train=float(actual),unused=seq==4,
                            candidate=None if candidate is None else float(candidate),
                            bounds=None if bounds is None else list(map(float,bounds)),
                            predictor=signature,model=sha256(w.astype("<f8").tobytes()).hexdigest(),
                            tasks=len(np.unique(ids)),events=len(y),observed=metrics(answers,y,ids)))
        ticks.append(tick())
        clocks.append([delta(a,b) for a,b in zip(ticks[:-1],ticks[1:],strict=True)]+[work])
    return dict(all=overall(predictions),later=overall(predictions[1:]),waves=results),clocks


METHODS = ("previous_coarse","previous_tight","random_coarse","random_tight")


def panel(waves,original=None):
    records,timing = {},{}
    for kind in KINDS:
        prior = original[kind] if original else None
        for tight in (False,True):
            key = kind+("_tight" if tight else "_coarse")
            records[key],timing[key] = replay(waves,kind,tight,prior)
            if prior and not tight:
                check(all(records[key][s]==prior[s] for s in ("all","later")),"original score")
    for i in range(4):
        expected = records[METHODS[0]]["waves"][i]
        for name in METHODS:
            entry = records[name]["waves"][i]
            check(expected["bill"]==entry["bill"],"matched costs")
    return records,timing
