"""Post-hoc arithmetic audit of selection and uncertainty, independent of the task code."""
from decimal import Decimal, localcontext
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROTOCOL = 'e426fa25eed742622b296f785712ecb089275176dae39c5577caf42213b2a457'
EVIDENCE = '349a58eb73834e6ad98ce81182d39c2467865a9df6f3d8b82c45417bacdffe6e'
Q = 1<<24


def check(record):
    def limits(price):
        threshold = Q*(1-(-Decimal(price)/16).exp())/(1-Decimal(-1).exp())
        return int(threshold),int(threshold)+1
    by_key = record['diagnostics']['by_condition']
    weights = record['weights']
    impact = {'observed':0,'unobserved':0}
    observed_only,missing_only = 0,0
    bounds = {}
    for name,c in by_key.items():
        a,b = limits(dict(B=2,C=3,D=6)[name[0]])
        def col(state):
            d,s,f,u,lo,hi = weights[state][name]
            assert d==s+f+u and lo==s*Q-b*d and hi==(s+u)*Q-a*d
            return d,s,f,u,lo,hi
        d,s,f,u,w,z = col('final')
        d0,s0,f0,u0,w0,z0 = col('initial')
        assert not u0
        assert (s-s0,f-f0,u)==(c.get('entered_wins',0),
                                    c.get('entered',0)-c.get('entered_wins',0),
                                    c.get('withheld',0))
        assert s==s0 or c.get('entered',0)
        assert not (c.get('entered',0) and c.get('withheld',0))
        if c.get('entered',0):
            assert w0>0 and w>0
            impact['observed']+=c['previous_task_changed_weights']
            observed_only+=c['different_weights_vs_readonly']
        if c.get('withheld',0):
            assert w0<=0 and w==w0-b*u and z==z0+(Q-a)*u
            impact['unobserved']+=c['previous_task_changed_weights']
            missing_only+=c['different_weights_vs_readonly']
            # Relabel all absent results, with final D held fixed. Replacing a missing
            # result by a confirmed success raises the lower margin exactly by Q.
            need = (-w)//Q+1
            assert 1<=need<=u and w+Q*(need-1)<=0<w+Q*need
            true_observed = c['withheld_wins']
            assert w<0<w+Q*u
            bounds[name]=dict(missing=u,pessimistic_all_failure=w,pessimistic_all_success=w+Q*u,
                              min_missing_successes_for_positive=need,
                              complete_run_wins=true_observed,
                              complete_run_positive=(w+Q*true_observed>0))
    effect = record['diagnostics']['effects']
    assert sum(impact.values())==effect['previous_task_changed_weights']
    assert observed_only+missing_only==effect['different_weights_vs_readonly']
    return dict(immediate_change_source=impact,reads_changed_from_observed=observed_only,
                reads_changed_from_missing=missing_only,censored=bounds)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    assert sha256((HERE/'PROTOCOL_ZH.md').read_bytes()).hexdigest()==PROTOCOL
    data = (HERE/'evidence.json').read_bytes()
    assert sha256(data).hexdigest()==EVIDENCE
    with localcontext() as ctx:
        ctx.prec = 90
        print(json.dumps(check(json.loads(data)),sort_keys=True,indent=2))
