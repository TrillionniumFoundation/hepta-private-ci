"""Synthetic authorized actions. The environment owns the hidden bit and the channel."""
from collections import Counter
from itertools import count as counter
from fractions import Fraction as F
import numpy as np
from ...terminal.feedback.trace import derive,key
from ..support import discrete,check,FULL

GROUPS=("normal","inverted","uninformative")
PROB=(FULL,1-FULL,F(1,2))


def worlds(w,seed,tag,count):
    return w.sample(derive(seed,tag+"/tasks"),count,tag)


def channel(ctx,actor,law,pub,when,rng,group):
    # Use only the latent target law. Deliver the read at its actual due
    # time. Sample a Bernoulli read error with an exact integer threshold.
    initial=ctx.initial(pub)
    prior=ctx.Oracle(pub,law,actor.confusion).posterior(initial)
    truth=int(float(rng.random())<prior)
    # Reliability 9/10 then the symmetric 65/66 decoder.
    symbol=truth ^ int(rng.integers(10)==0)
    symbol^=int(rng.integers(66)==0)
    if group=="inverted":
        symbol=1-symbol
    elif group=="uninformative":
        symbol=int(rng.integers(2))
    check(group in GROUPS and when in (4,5))
    return truth,symbol


def checked_action(ctx,pub,slot,symbol,action,fee):
    state=ctx.initial(pub)
    seen=0
    for i in range(6):
        a=2 if i==slot else 1
        due=ctx.due_request(pub,state,a)
        event=None
        if due is not None:
            check(due==6 and i==5)
            event=dict(observation_tick=6)
            if symbol is None:
                event["failure"]=True
            else:
                event["observation"]=symbol
            seen+=1
        state=ctx.successor(pub,state,a,event)
    check(seen==1 and abs(state["charges"]-fee/800)<1.e-13 and state["pending"] is None)
    check((symbol is None)==(action is None))
    if symbol is not None:
        record,=state["history"]
        check(record["observation"]==symbol and record["observation_tick"]==6)
    final=ctx.successor(pub,state,0 if action is None else 4+action)
    check(final["terminal"] and final["submitted"]==action)


def use(ctx,actor,law,pub,cfg,rng,group,reverse):
    fee,f,slot=cfg
    if rng.integers(100)<f:
        checked_action(ctx,pub,slot,None,None,fee)
        return None
    truth,symbol=channel(ctx,actor,law,pub,slot,rng,group)
    action=symbol^int(reverse)
    checked_action(ctx,pub,slot,symbol,action,fee)
    return symbol,action,bool(action==truth)


def population(ctx,actor,law,w,seed,tag,j,group,window):
    from hashlib import sha256
    rng=np.random.default_rng(derive(seed,tag+"/measurements"))
    rows=Counter()
    digest=sha256()
    for serial in counter():
        check(serial<128)
        for pub in worlds(w,seed,tag+"/"+str(serial),512):
            rows["tasks"]+=1
            rows["calls"]+=1
            digest.update(bytes.fromhex(key(pub)))
            cfg=discrete(pub)
            if cfg is None:
                continue
            rows["attempts"]+=1
            rows["fee_800"]+=cfg[0]
            rows["calls"]+=6
            reverse=(window.next+j)%2==1
            result=use(ctx,actor,law,pub,cfg,rng,group,reverse)
            if result is None:
                rows["read_failure"]+=1
                continue
            window.append(window.next,*result,allowed=True)
            rows["submitted"]+=1
            rows["correct_without_normalization"]+=int(result[2])
            rows["reverse"]+=int(reverse)
            if window.next==4096:
                check(rows["reverse"]==2048 and rows["attempts"]==4096+rows["read_failure"])
                return dict(usage=dict(rows),tasks=digest.hexdigest(),frame=window.report().hex())
