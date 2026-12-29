"""Selected-path work differs from complete offline tree enumeration."""
import modal_path_budget as old
from modal_recording import cost,KEYS
import h2_contract as C


def branch(mode,slots):
    value=old.branch(mode,slots)
    width=94*slots if mode==0 else (0,768,8000,6144)[mode]
    return old.add(value,cost(scalar_multiply=width,scalar_add=2*width,tanh=0 if mode==0 else width))


def limits(slots):
    variants=tuple(branch(m,slots) for m in C.MODES)
    maximum=cost(**{k:max(x[k] for x in variants) for k in KEYS})
    return old.add(old.prefix(slots),old.controller(),old.controller(),maximum,maximum,old.finish())


def view(path,slots):
    C.path(path);used=old.prefix(slots)
    for mode,sign in path:used=old.add(used,old.controller(),branch(mode,slots))
    result={'profile':C.PROFILE,'path':path,'limits':limits(slots),'reserved':used,'failed':False,
        'clock_scope':'actual-selected-path-primitive-budget','kernel_reference_clock_is_separate':True,
        'offline_counterfactual_work_not_this_ledger':True}
    if any(used[k]>result['limits'][k] for k in KEYS):raise ValueError('Path budget exceeded')
    return result


def allowed(path,slots):
    current=view(path,slots)
    if len(path)==2:
        if any(current['reserved'][k]+old.finish()[k]>current['limits'][k] for k in KEYS):
            raise ValueError('Forced terminal must afford complete output')
        return (True,False,False,False,False)
    tails=(old.add(old.controller(),old.finish()),)+tuple(old.add(old.controller(),branch(m,slots),old.finish()) for m in C.MODES)
    result=tuple(all(current['reserved'][k]+t[k]<=current['limits'][k] for k in KEYS) for t in tails)
    if result!=(True,)*5:raise ValueError('No silently masked action in full-support qualification')
    return result


def offline_limits(slots,*,emit):
    work=old.prefix(slots)
    for _ in range(9):work=old.add(work,old.controller(),cost(actor=1,kernel=4))
    for _ in range(9):
        for mode in C.MODES:
            edge=branch(mode,slots);edge['actor']=edge['kernel']=0
            work=old.add(work,edge,edge)
    if emit:
        for _ in range(73):work=old.add(work,old.finish())
    return work
