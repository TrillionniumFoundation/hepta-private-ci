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
from .plane import guarded,installed
from .wire import EXTRA,KINDS,install,projected_reply,single,upstream


STAGES = ("predict","history","price","opening","prepare","project","single","plane","install","audit")


def overall(records):
    return metrics(*(np.concatenate(items) for items in zip(*records,strict=True)))


def replay(waves,kind,baseline=None,absolute=None):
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
        h,v,z,active,direction,cost,nxt,nominal = upstream(rows,quotes,seq,state,previous,kind)
        ticks.append(tick())
        inputs = [prepare(*rows[i]) for i in roster(root)]
        ticks.append(tick())
        center,radius,cost["reply"] = projected_reply(inputs,v,z,active,seq)
        ticks.append(tick())
        old = single(h,v,center,radius)
        ticks.append(tick())
        if active and kind!="matched":
            choice,proposal,reason,bounds = guarded(h,v,z,old,center,radius)
        else:
            reason = "matched" if active else "single"
            choice,proposal,bounds = (*old,0.),None,None
        ticks.append(tick())
        w,account = install(v,z,choice,active,nxt,seq)
        cost.update(account)
        state = nxt
        if kind!="plain":
            previous = [Prior(seq,direction) for i in range(8)]
        ticks.append(tick())
        credit = sum(quotes)-quotes[root]
        fee = cost.total()
        balance += credit-fee
        check(fee<=nominal and balance>=state.balance>=0,"actual allowance")
        if baseline:
            reference = baseline["ledger"][seq-1]
            check([root,state.root,credit,nominal,state.balance,state.virtual]==reference[:6],"nominal")
            initial = absolute["paths"]["normal"]["absolute"]["fees"][seq-1]
            check(fee==initial+int(active)*EXTRA,"extended debit")
        reference = installed(v,z,(*old,0.))
        base = loss(inputs,reference)
        actual = loss(inputs,w)-base
        check(actual<=0 and (actual<0)==(reason=="accepted"),"installed loss")
        candidate = loss(inputs,installed(v,z,proposal))-base if proposal is not None else None
        if bounds:
            check(bounds[0]<=candidate<=bounds[1],"certificate")
        results.append(dict(root=root,credit=credit,nominal=nominal,balance=balance,fee=fee,bill=dict(cost),
                            active=active,reason=reason,train=float(actual),unused=seq==4,
                            candidate=None if candidate is None else float(candidate),
                            bounds=None if bounds is None else list(map(float,bounds)),
                            predictor=signature,model=sha256(w.astype("<f8").tobytes()).hexdigest(),
                            tasks=len(np.unique(ids)),events=len(y),observed=metrics(answers,y,ids)))
        ticks.append(tick())
        clocks.append([delta(a,b) for a,b in zip(ticks[:-1],ticks[1:],strict=True)])
    return dict(all=overall(predictions),later=overall(predictions[1:]),waves=results),clocks


def panel(waves,baseline=None,absolute=None):
    records,timing = {},{}
    for key in KINDS:
        records[key],timing[key] = replay(waves,key,baseline,absolute)
    plain,paid = records["plain"],records["matched"]
    for category in ("later","all"):
        if baseline:
            check(plain[category]==baseline[category]["shared"],"same starting score")
        check(paid[category]==plain[category],"matched single")
    for i,entry in enumerate(plain["waves"]):
        reference = paid["waves"][i]
        check(all(entry[k]==reference[k] for k in ("predictor","model","observed")),"single parity")
        for mode in ("previous","random"):
            current = records[mode]["waves"][i]
            check(reference["bill"]==current["bill"] and reference["active"]==current["active"],"matched fees")
            if current["reason"]!="accepted":
                check(reference["model"]==current["model"],"fallback")
    return records,timing
