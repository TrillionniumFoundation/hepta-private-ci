"""Rolling credits, persistent exact prefixes and all-or-nothing scheduled exchanges."""
from collections import Counter
from time import perf_counter_ns

import numpy as np
from scipy.linalg import solve

from ..direct_personal.edit import dual
from ..direct_shards.scoring import metrics
from ..direct_shards.wire import N
from ..direct_socket.wire import TERMINAL
from ..direct_stream.protocol import SCHEDULE,start
from ..model import check
from ..transport.frames import HEADER
from .wire import acknowledge,decode,encode,publish,size,stats


PERMUTATION = np.random.default_rng(70017).permutation(64)
COLUMNS = {f"first{d}":np.arange(d) for d in (16,32,64)}
COLUMNS.update({f"random{d}":PERMUTATION[:d] for d in (16,32)})
MODES = {"b4":(4,4),"b8":(8,8),"b32":(32,32),"matched4":(4,32),
         "matched8":(8,32),"uncapped":(64,64)}
PRIMARY = "first64_all_b8"
FIELDS = ("credit","requested","charged","balance","virtual","pending_rows","accepted")


def prices(d,up,bits):
    return up+7*(HEADER.size+size(d,bits))+TERMINAL


def reserve(actual,virtual,credit,d,up,bits,limit):
    check(credit>=SCHEDULE and up>0 and virtual<=actual and limit>=bits,"balance")
    price,barrier = prices(d,up,bits),prices(d,up,limit)
    eligible = virtual+credit-SCHEDULE
    take = limit==64 or eligible>=barrier
    spent = SCHEDULE+int(take)*price
    rest = actual+credit-spent
    left = eligible-int(take)*barrier
    check(limit==64 or 0<=left<=rest,"funding")
    return take,spent,rest,left


def solution(state,d):
    a = np.zeros((d,d))
    a[np.triu_indices(d)] = state[:-d]
    a.flat[::d+1] += 4.
    return solve(a,state[-d:].astype(float),assume_a="pos",lower=False)


def verify(states,centers,rows,idx,leave):
    d = len(idx)
    error = 0.
    ranks = []
    for node in range(8 if leave else 1):
        included = rows[:node]+rows[node+1:] if leave else rows
        a = np.concatenate([x[:,idx] for x,_ in included])
        y = np.concatenate([v for _,v in included])
        check(np.array_equal(a.T@y,states[node][-d:]) and
              np.array_equal((a.T@a)[np.triu_indices(d)],states[node][:-d]),"exact pooled moments")
        beta = np.linalg.solve(a.T@a+4.*np.eye(d),a.T@y)
        error = max(error,float(np.max(abs(centers[node]-beta))))
        ranks.append(int(np.linalg.matrix_rank(a)))
    check(error<=1.e-9,"row reconstruction")
    return error,min(ranks),max(ranks)


def score(steps):
    ids,y,p,q = (np.concatenate(v) for v in zip(*steps,strict=True))
    return dict(shared=metrics(p,y,ids),edited=metrics(q,y,ids))


def evaluate(waves,credits,cols,leave,bits,limit):
    idx = np.r_[0,1+cols]
    d = len(idx)
    shared = [start().astype(float) for _ in range(8)]
    local = shared
    history = [[] for _ in range(8)]
    seen = [0]*8
    states = [np.zeros(d*(d+3)//2,"<i8") for _ in range(8)]
    actual = virtual = 0
    outputs,ledger = [],[]
    timing,cost = Counter(),Counter()
    errors = dict(quantization=0.,equation=0.,rank_min=None,rank_max=None)
    for seq,(blocks,credit) in enumerate(zip(waves,credits,strict=True),1):
        begin = perf_counter_ns()
        design = [np.c_[np.ones(len(x)),x] for x,_,_ in blocks]
        def predict(models):
            return np.concatenate([np.clip(a@beta,0.,1.) for a,beta in zip(design,models,strict=True)])
        p,q = predict(shared),predict(local)
        predicted = perf_counter_ns()
        y,ids = (np.concatenate(v) for v in zip(*(b[1:] for b in blocks),strict=True))
        outputs.append((ids,y,p,q))
        for node,(_,v,_) in enumerate(blocks):
            history[node].append((design[node],v.astype(float)))
        rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in history]
        merged = perf_counter_ns()
        counts = [stats(a[seen[i]:,idx],v[seen[i]:]) for i,(a,v) in enumerate(rows)]
        moments = perf_counter_ns()
        packets = [encode(counts[i],int(counts[i][0]),i,seq) for i in range(1,8)]
        up = sum(len(blob) for blob,_ in packets)
        encoded = perf_counter_ns()
        take,spent,actual,virtual = reserve(actual,virtual,credit,d,up,bits,limit)
        cost.update(schedule=SCHEDULE,proposed_upload=up,proposed_plain=sum(b for _,b in packets))
        charged = perf_counter_ns()
        timing.update(prediction=predicted-begin,append=merged-predicted,moments=moments-merged,
                      compress=encoded-moments,scheduling=charged-encoded)
        if take:
            incoming = [counts[0]]
            for node,(blob,_) in enumerate(packets,1):
                restored = decode(blob,node,seq,d)
                check(np.array_equal(restored,counts[node]),"exact round trip")
                incoming.append(restored)
            states = [v+u for v,u in zip(states,incoming,strict=True)]
            seen = [len(v) for _,v in rows]
            decoded = perf_counter_ns()
            total = sum(states)
            own = [total-v for v in states] if leave else [total]*8
            centers = [solution(v,d) for v in own] if leave else [solution(total,d)]*8
            fitted = perf_counter_ns()
            received,down = publish(centers,bits,seq)
            shared = [np.zeros(N) for _ in range(8)]
            for node,v in enumerate(received):
                shared[node][idx] = v
            installed = perf_counter_ns()
            ack = acknowledge(seq)
            check(up+down+ack+SCHEDULE==spent,"exchange")
            ended = perf_counter_ns()
            cost.update(upload=up,plain=sum(b for _,b in packets),down=down,ack=ack,updates=1)
            error,low,high = verify(own,centers,rows,idx,leave)
            errors["equation"] = max(error,errors["equation"])
            errors["rank_min"] = low if errors["rank_min"] is None else min(low,errors["rank_min"])
            errors["rank_max"] = high if errors["rank_max"] is None else max(high,errors["rank_max"])
            errors["quantization"] = max(errors["quantization"],float(np.max(abs(
                np.stack(centers)-np.stack(received)))))
            audited = perf_counter_ns()
            timing.update(decode=decoded-charged,solve=fitted-decoded,distribution=installed-fitted,
                          acknowledgement=ended-installed,audit=audited-ended)
        pending = sum(len(v)-seen[i] for i,(_,v) in enumerate(rows))
        check((pending==0)==take,"all or none")
        ledger.append([credit,SCHEDULE+prices(d,up,bits),spent,actual,virtual,pending,int(take)])
        ready = perf_counter_ns()
        local = [dual(a,v,b) for (a,v),b in zip(rows,shared,strict=True)]
        finished = perf_counter_ns()
        timing.update(edit=finished-ready,total=finished-begin)
        if seq==len(waves):
            timing["last_edit"] = finished-ready
    check(sum(r[2] for r in ledger)==sum(cost[k] for k in ("schedule","upload","down","ack")),
          "traffic")
    return dict(all=score(outputs),later=score(outputs[1:]),ledger=ledger,
                cost=dict(cost),audit=errors),dict(timing)
