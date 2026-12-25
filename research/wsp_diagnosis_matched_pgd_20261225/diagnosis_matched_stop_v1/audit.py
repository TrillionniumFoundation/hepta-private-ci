"""Read retained PGD final vectors and scalar traces, with no new optimization."""
from fractions import Fraction
from pathlib import Path
from datetime import datetime,timezone
import json
import hashlib
import math
import sys
import time
import numpy as np


def f(x):return Fraction.from_float(float(x))
def out(x):
    if isinstance(x,Fraction):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,dict):return {k:out(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [out(v) for v in x]
    return x


def exact_gradient(H,T,D,rows):
    h=[[f(x) for x in row] for row in H]
    t=[[f(x) for x in row] for row in T]
    d=[[f(x) for x in row] for row in D]
    n=len(H);width=H.shape[1]
    G=[[sum(row[i]*row[j] for row in h)/n for j in range(width)] for i in range(width)]
    N=[[sum(t[a][row]*h[a][j] for a in range(n))/n for j in range(width)] for row in rows]
    g=[[sum(d[a][i]*G[i][j] for i in range(width))-N[a][j] for j in range(width)] for a in range(len(rows))]
    return d,g


def bound(H,T,D,rows,R):
    d,g=exact_gradient(H,T,D,rows)
    r=f(R);d2=sum(x*x for row in d for x in row)
    assert d2<=r*r
    g2=sum(x*x for row in g for x in row)
    if not r or not g2:
        return {'bound':Fraction(0),'zero_case':True,'radius_slack_term':Fraction(0),'stationarity_term':Fraction(0)}
    proposed=math.sqrt(float(g2))/float(r)
    assert math.isfinite(proposed) and proposed>0,'UNSUPPORTED_MULTIPLIER_PROPOSAL'
    multiplier=f(proposed)
    residual2=sum((g[a][j]+multiplier*d[a][j])**2 for a in range(len(d)) for j in range(len(d[0])))
    radial=multiplier*(r*r-d2)/2
    stationarity=residual2/(2*multiplier)
    dot=sum(d[a][j]*g[a][j] for a in range(len(d)) for j in range(len(d[0])))
    expanded=dot+multiplier*r*r/2+g2/(2*multiplier)
    assert radial>=0 and stationarity>=0 and radial+stationarity==expanded
    return {'bound':radial+stationarity,'zero_case':False,'radius_slack_term':radial,
            'stationarity_term':stationarity,'lambda':multiplier,'lambda_rule':'positive binary64 estimate sqrt(float(exact_g2))/R; any positive lambda is valid',
            'exact_gradient_norm2':g2,'exact_D_norm2':d2}


def main():
    start=time.process_time();wall=time.perf_counter()
    own=Path(__file__).resolve().parent
    inputs,results=map(Path,sys.argv[1:])
    contract=json.loads((own/'PROTOCOL.json').read_text())
    freeze=json.loads((own/'EXECUTION_FREEZE.json').read_text())
    for row in freeze['files']:
        assert hashlib.sha256((own/row['path']).read_bytes()).hexdigest()==row['sha256']
    records=[]
    for case in contract['cases']:
        with np.load(inputs/case['case']/'COMMON_REPAIR_INPUTS.npz',allow_pickle=False) as bank:
            H,T=bank['H'],bank['T']
        assert hashlib.sha256(H.tobytes()).hexdigest()==case['H_SHA256']
        assert hashlib.sha256(T.tobytes()).hexdigest()==case['T_SHA256']
        for domain,rows in [('full',tuple(range(10))),('row',(case['row'],))]:
            name=domain+'_NumPy_PGD'
            file=results/case['case']/(name+'.npz')
            assert hashlib.sha256(file.read_bytes()).hexdigest()==case['candidate_sha256'][domain]
            with np.load(file,allow_pickle=False) as bank:D=bank['continuous_delta']
            value=bound(H,T,D,rows,case['R'])
            raw=json.loads((results/case['case']/(name+'.json')).read_text())
            trace=raw['fit']['trace_not_selectable']
            assert trace[-1]['step']==1024
            equal=[x['step'] for x in trace if x['loss']==trace[-1]['loss']]
            records.append({'case':case['case'],'domain':domain,'existing_candidate_step':1024,
                'direct_answer_independent_bound':value,'bound_float':float(value['bound']),
                'sampled_steps':[x['step'] for x in trace],'trace_fields':sorted(set().union(*(set(x) for x in trace))),
                'first_sample_with_same_rounded_loss_as_final':min(equal),
                'loss_equality_is_retrospective_not_stopping_evidence':True,
                'intermediate_D_or_gradient_retained':False,'earliest_certified_stop':None,
                'counterfactual_saved_updates':None,'new_optimizer_updates':0})
    report={'schema':'hepta.wsp.readonly_stopping_gap_audit.v1','at_utc':datetime.now(timezone.utc).isoformat(),
            'records':records,'new_exact_gradient_evaluations':6,'new_optimizer_updates':0,
            'new_direct_solves':0,'new_model_calls':0,'new_test_array_reads':0,
            'stopping_epsilon_chosen':None,'cadence_chosen':None,'earlier_stop_claimed':False,
            'continuous_gap_not_F32_or_quality_acceptance':True,
            'CPU_seconds':time.process_time()-start,'wall_seconds':time.perf_counter()-wall}
    output=own/'RESULT.json';assert not output.exists()
    output.write_text(json.dumps(out(report),indent=2)+'\n')
    print(json.dumps({'bounds':[x['bound_float'] for x in records],
                      'loss_equal_sample':[x['first_sample_with_same_rounded_loss_as_final'] for x in records],
                      'CPU_seconds':report['CPU_seconds'],'earliest_stop_known':False,'new_updates':0}))


if __name__=='__main__':main()
