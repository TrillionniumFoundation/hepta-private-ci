from collections import Counter
from pathlib import Path
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_compose_exit.force import Controller
from ..direct_compose_exit.schedule import cohort
from ..direct_compose_needed.replay import ordering,provider
from ..direct_compose_needed.request import dispatch
from .codec import packet,expand,MODES,Index,handshake,deliver


def workload(groups,old,presets,prior,rule):
    ctrl = Controller(old)
    schedule = presets["rules"][rule]["optimum"]
    order = ordering(schedule,ctrl.order,"fixed")
    baseline = prior[rule]["fixed"]["cost"]["attached"]
    states = []
    costs = Counter()
    for group in groups.values():
        ask = provider(group)
        def gather(i,kind):
            body = ask(i,kind)
            if kind=="raw":
                states.append(body)
            check(kind not in ("length","framed"),"attached protocol")
            return body
        _,_,bill = dispatch(ctrl,rule,"attached",order,gather)
        costs.update(bill)
    check(len(states)==costs["state_queries"] and sum(map(len,states))==costs["delta"],"payloads")
    check(all(costs[k]==v for k,v in baseline.items() if k not in ("win","loss","saved","runs","no_delta")),
          "control")
    return states,costs


def sizes(states,common,sender,receiver,domain,db_size):
    outcomes = {}
    release = (1,1 if domain=="airline" else 2)
    for mode in MODES:
        counts = Counter()
        ok,setup = handshake(release,release,True,mode)
        check(ok==mode,"ready")
        fallback,_ = handshake(release,release,False,mode)
        deny,_ = handshake(release,(2,release[1]),True,mode)
        check(fallback=="raw" and deny is None,"fallback and denial")
        for raw in states:
            frame = packet(raw,sender,mode)
            decoded = expand(frame,receiver,mode,len(raw))
            check(decoded==raw,"round trip")
            counts["frames"] += 1
            counts["payload"] += len(frame)
            counts["largest"] = max(counts["largest"],len(frame))
            counts["larger_than_raw"] += len(frame)>len(raw)
            actual = MODES[frame[0]] if mode=="mixed" else mode
            counts["format/"+actual] += 1
            counts["frame_headers"] += 4*(actual!="raw")+int(mode=="mixed")
            for tag,faults,accept in (("retry",("truncated",),True),
                                      ("external_signal",("marked_mismatch",),True),
                                      ("closed",("truncated","truncated"),False)):
                outcome,used,attempts = deliver(raw,sender,receiver,mode,faults)
                check(outcome==accept and attempts==2,"recovery")
                counts[tag+"_bytes"] += used
                counts[tag+"_accepted"] += outcome
        overhead = common["bytes"]-common["delta"]+len(states)
        warm = overhead+counts["payload"]
        needs = mode in ("patch","patch_zlib","mixed")
        rates = {}
        for times in (1,10,100):
            rates[times] = dict(
                ready=F(warm*times+3*setup,times),
                cold=F(warm*times+3*setup+int(needs)*db_size,times))
        outcomes[mode] = dict(counts=counts,shared=overhead,acks=len(states),setup=3*setup,
            raw_if_missing=overhead+common["delta"]+3*setup,denied=3*setup,
            warm=warm,first=warm+3*setup,rates=rates)
    return outcomes


def evaluate(archive,d,engine,old,presets,prior,reverse):
    groups = cohort(archive,d,engine,False,reverse)
    sender = Index.from_base(engine.base)
    receiver = Index.from_base(engine.base)
    db_size = (Path(archive).resolve().parents[3]/f"data/tau2/domains/{d}/db.json").stat().st_size
    out = dict(database_bytes=db_size,rules={})
    for rule in ("majority","both","state_normal"):
        states,previous = workload(groups,old,presets,prior,rule)
        out["rules"][rule] = dict(previous=previous,
            modes=sizes(states,previous,sender,receiver,d,db_size))
    return out
