"""Post hoc exhaustive trigger-location stress and independent certification check."""
from adapt import *
from collections import Counter
from bank import physical_score
def coverage(z,log):
    # Ignore the learner's partial-membership bits and derive the full compatible set
    # from the probes. Consider only stage >= 8 and a nonzero residual.
    valid=[]
    for t in TRIPLES:
        if all(bool(t&q==t)==bool(v) for q,v in log):valid.append(t)
    cert=np.array([len({int(t&q==t) for t in valid})==1 for q in range(M)])
    assert np.array_equal(cert,z.certain())
    return len(valid)
def run():
    agent=Learner()
    counts=Counter()
    starting=agent.fingerprint()
    probes=0
    checks=0
    recovered=0
    max_gap=0.
    branches=0
    for sign in [-1,1]:
        for h in TRIPLES:
            # Every transition belongs to the declared domain.
            target=np.array([4096*(-1)**i*sign for i in range(7)])
            c=8*sign
            truth=((CODES+1)//2)@target+c*((MASKS&h)==h)
            obs=[]
            tickets=[]
            seen=set()
            reached=np.zeros(M,bool)
            while agent.next_probe(0) is not None:
                q=agent.next_probe(0)
                assert q not in seen and not HOLD[q]
                seen.add(q)
                token,_,_,_=agent.observe(0,q,int(truth[q]))
                tickets.append(token)
                p=agent.current(0)
                if q.bit_count()==6:obs.append((q,int(truth[q]-((CODES[q]+1)//2)@target)))
                if p.stage>=8:
                    unambiguous=(coverage(p,obs)==1)
                    assert p.done==unambiguous
                    branches+=1
                certified=p.certain()
                assert np.all(~reached|certified)
                reached=certified
                y=agent.res.raw(agent.W)[0]
                checks+=int(certified.sum())
                probes+=1
                assert np.all(np.rint(y[certified])==truth[certified])
                max_gap=max(max_gap,float(abs(y[certified]-truth[certified]).max()))
                if p.stage==9 and h==TRIPLES[0]:
                    clone=Learner.restore(agent.export())
                    assert clone.fingerprint()==agent.fingerprint()
                    while clone.next_probe(0) is not None:
                        a=clone.next_probe(0)
                        clone.observe(0,a,int(truth[a]))
                    assert np.all(np.rint(clone.res.raw(clone.W)[0])==truth)
                    recovered+=1
            assert reached.all() and p.trigger()==h
            counts[len(obs)]+=1
            for t in reversed(tickets):agent.undo(t)
            assert agent.fingerprint()==starting
    assert max(counts)==6 and min(counts)==3
    # This many distinct functions per source. Exact integer counting, no floating logarithm.
    functions=(2*4096+1)**7*(1+16*len(TRIPLES))
    return dict(trigger_cases=sum(counts.values()),extremal_gain=8,probes=probes,
        complement_counts=dict(counts),minimum_worst_case=(len(TRIPLES)-1).bit_length(),
        branches_verified=branches,certified_checked=checks,max_observed_discrepancy=max_gap,
        resumed=recovered,restored=True,functions_per_source=functions,
        minimum_bits_per_source=(functions-1).bit_length(),minimum_bits_for_twenty=(functions**20-1).bit_length())
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
