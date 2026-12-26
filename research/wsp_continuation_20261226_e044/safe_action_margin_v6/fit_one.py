"""One declared family/anchor; common support and objective within main methods."""
from fractions import Fraction as F
import time
import numpy as np
import checkpoint_edit as edit
import compile_problem
import margin_solver as solver
import research_io as iohelper


def fit_one(root,family,anchor,expected_compile):
    start=time.monotonic();cpu=time.process_time();p,model,base=iohelper.checked(root)
    assert family in iohelper.FAMILIES and anchor in iohelper.ANCHORS
    variant={'direct_no_safety':'no_safety','direct_old_occupancy':'old_occupancy'}.get(family,'full')
    method=family if family in iohelper.METHODS else 'direct'
    A,b,compiled=compile_problem.read_problem(root,anchor,expected_compile,variant)
    assert compiled['protocol']==iohelper.pin((root/'PROTOCOL.json').read_bytes())
    label=family+'_'+anchor
    if not compiled['anchors'][anchor]['available']:
        delta=np.zeros(147);run={'method':method,'termination':'no_safe_positive_anchor',
            'CPU_seconds':0.0,'counts':{'gradient_updates':0,'quadratic_steps':0}}
        assert np.all(b<=0)
        requested={'objective':'0','lower_bound':'0','gap_upper_bound':'0','feasible':True,
            'reason':'zero point attains universal nonnegative objective lower bound'}
        status='no_anchor_zero_edit'
    else:
        function={'direct':solver.direct,'adam':solver.adam,'apg':solver.accelerated}[method]
        delta,run=function(A,b)
        requested=solver.exact_certificate(A,b,delta)
        status='fitted_candidate'
    request_name=label+'.requested.f64le'
    with (root/request_name).open('xb') as stream:stream.write(np.asarray(delta,dtype='<f8').tobytes())
    # Saved-word failure is an arm result. No radial retry or optimizer change.
    try:
        written,entry=iohelper.save_candidate(root,label,base,delta,solver.RADIUS)
        actual=[F(float(v))-F(float(u)) for u,v in zip(iohelper.head(base).flat,iohelper.head(written).flat)]
        if compiled['anchors'][anchor]['available']:
            realized=solver.exact_certificate(A,b,actual)
        else:
            assert all(v==0 for v in actual)
            realized=requested.copy()
        assert realized['feasible']
        error=None
    except edit.BudgetError as exc:
        status='saved_word_budget_failure';entry=None;realized=None;error=str(exc)
    result={'schema':'hepta-safe-margin-fit-one-v6','label':label,'status':status,
        'family':family,'method':method,'variant':variant,'anchor':anchor,'compiled':expected_compile,
        'requested_delta':{'file':request_name,'identity':iohelper.pin((root/request_name).read_bytes())},
        'candidate':entry,'requested_certificate':requested,'realized_certificate':realized,
        'optimizer':run,'error':error,'runtime':iohelper.runtime(),
        'protocol':iohelper.pin((root/'PROTOCOL.json').read_bytes()),'source_manifest':p['sources'],
        'selection_worlds_generated':0,'test_worlds_generated':0,'independent_law_loaded':False,
        **iohelper.timing(start,cpu)}
    iohelper.save(root/('FIT_'+label+'.json'),result)
    return result
