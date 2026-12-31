"""Lookahead for safe futility only. No mutation, no pending evidence returned."""
from seq_e import Gate,integer,check,step,TABLE,MAX_N

def fastest_extra(gate,budget):
    """Least additional pairs to cross (gain, retain, both), None if unreachable.
    Assumes any legal pair may be observed. This supplies no positive evidence.
    """
    budget=integer(budget)
    check(isinstance(gate,Gate) and 0<=budget<=MAX_N-gate.n,'remaining horizon')
    horizons=[]
    for i,z in enumerate((2,0)):
        d=0 if gate.hits[i]is not None else None
        if d is None:
            state=gate.data[i]
            for n in range(1,budget+1):
                state,_,hit=step(state,TABLE[i,z],gate.b,gate.t)
                if hit:
                    d=n
                    break
        horizons.append(d)
    return (*horizons,None if None in horizons else max(horizons))
