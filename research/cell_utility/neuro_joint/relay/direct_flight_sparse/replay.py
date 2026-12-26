from ..direct_flight.run import tick
from ..direct_flight.simulator import check,digest
from ..direct_flight_prior.learning import project
from ..direct_flight_prior.compare import market
from .kernel import CASES8,active,dense,label,record,WIDTH,python_update


def run_native(daily,calls,method,mode,days,requests,outcomes,reference,reverse,clock):
    state = [{} for _ in range(8)]
    check(len(days)==12,"calendar")
    predictions = []
    counts = [0,0,0]  # absent, cold, mature
    end_states = []
    for d,(_,targets) in enumerate(days,1):
        start = tick()
        prices = [{k:(s,n) for k,(n,s) in bank.items()} for bank in state]
        predictions.append(prices)
        record(clock,"predict",start)
        for i,obs in enumerate(targets):
            prior = state[i]
            counts[0] += WIDTH-len(obs)
            expected = prior.copy()
            for k,y in obs.items():
                n,s = prior.get(k,(0,0))
                counts[1+int(n>0)] += 1
                expected[k] = n+1,s+y
            state[i] = daily(calls,method,mode,d,prior,obs,expected,clock)
        end_states.append(digest(state))
    expected = reference["learning"]["mean"]
    check(digest(predictions)==expected["forecast"] and digest(state)==expected["state"],"local prices")
    check(counts[1:]==[expected["cold"][0],expected["repeat"][0]],"same observed mask")
    start = tick()
    frames,extra = project("mean",days,predictions)
    record(clock,"project",start)
    old = reference["profiles"]["mean"]
    check(digest(frames)==old["candidates"] and extra==old["extra"],"all proposal identities")
    start = tick()
    event,_ = market(frames,requests,outcomes,reverse,{})
    record(clock,"service",start)
    # The three fields relative to a baseline are already checked by the older comparison.
    check(all(event[k]==old[k] for k in event if k not in ("lost","changed","recovered")),
          "paid requests and traffic")
    return dict(counts=counts,closures=digest(end_states),forecasts=digest(predictions),
                candidates=digest(frames),published=event["messages"],assignments=event["chosen"],
                net=event["net"],sales=event["sales"],background=event["background"])


def exercise(calls,i,days,requests,outcomes,reference,reverse,clock):
    answer = None
    banks = [{} for _ in range(8)]
    for _,targets in days:
        for k,obs in enumerate(targets):
            t = tick()
            banks[k] = python_update(banks[k],obs)
            record(clock,"python",t)
    check(digest(banks)==reference["learning"]["mean"]["state"],"pure dictionary")
    rotation = CASES8[i%8:]+CASES8[:i%8]
    for shape,key,mode in reversed(rotation) if reverse else rotation:
        daily = active if shape=="active" else dense
        actual = run_native(daily,calls[shape],key,mode,days,requests,outcomes,reference,reverse,
                            clock.setdefault("native",{}).setdefault(label(shape,key,mode),{}))
        if answer is None:
            answer = actual
        check(answer==actual,"identical daily paths")
    return answer
