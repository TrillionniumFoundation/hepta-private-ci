"""Integer selected-path budget, separate from offline table enumeration.

Counts are the same explicit primitive convention as modal_recording. They
are not timings, hidden MAC estimates, or a continuous portfolio allocation.
The common prefix is verified against its actually reserved ledger delta.
"""
from modal_recording import cost,KEYS


def _k(k):
    if type(k) is not int or not 0<=k<=4:raise ValueError('Input-only text slots')
    return k


def add(*rows):
    if any(set(r)!=set(KEYS) for r in rows):raise ValueError('Complete resource vectors')
    return cost(**{k:sum(r[k] for r in rows) for k in KEYS})


def prefix(k):
    _k(k)
    return cost(input=1,initial=1,readout=1,head4=1,actuator=4,
        scalar_multiply=283328+1598*k,scalar_add=298240+1598*k,tanh=14912)


def controller():
    return cost(critic=1,routing_policy=1,scalar_multiply=115,scalar_add=115,sigmoid=5)


def finish():
    return cost(compose=1,serialize=4,decode=4,visible_check=4)


def branch(modality,k):
    _k(k)
    if type(modality) is not int or modality not in range(4):raise ValueError('One modal action')
    n=(0,768,8000,6144)[modality]
    return cost(actor=1,kernel=1,q_step=16,readout=1,head4=1,actuator=1,
        scalar_multiply=5+(1598*k if modality==0 else 19*n),
        scalar_add=10+(1598*k if modality==0 else 20*n),tanh=5+n)


def fixed_limits(k):
    alternatives=tuple(branch(m,k) for m in range(4))
    upper=cost(**{key:max(x[key] for x in alternatives) for key in KEYS})
    return add(prefix(k),controller(),finish(),upper)


def view_from_actual_prefix(before,after,k):
    if set(before)!=set(KEYS) or set(after)!=set(KEYS):raise ValueError('Two actual ledger snapshots')
    delta={key:after[key]-before[key] for key in KEYS}
    if delta!=prefix(k):raise ValueError('The actual common prefix differs from its declared work')
    return {'limits':fixed_limits(k),'reserved':delta,'failed':False,
        'scope':'selected-path allowance after actually executed common prefix',
        'offline_counterfactual_enumeration_is_accounted_separately':True}


def allowed(view,k):
    if view.get('failed') is not False:raise ValueError('Successful actual prefix required')
    if view['limits']!=fixed_limits(k) or view['reserved']!=prefix(k):
        raise ValueError('Frozen first-profile path allowance and actual prefix')
    tails=(add(controller(),finish()),)+tuple(add(controller(),finish(),branch(m,k)) for m in range(4))
    result=tuple(all(view['reserved'][key]+tail[key]<=view['limits'][key] for key in KEYS) for tail in tails)
    if not result[0]:raise ValueError('Stop including its critic and codec must remain feasible')
    return result
