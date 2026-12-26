"""Read-only rounding-cell proof at the six existing final PGD states."""
from pathlib import Path
from fractions import Fraction
from datetime import datetime,timezone
import hashlib
import json
import math
import sys
import time
import numpy as np
from bounds import f,rational,norm2,distance_bound,rounding_cells

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def portable(x):
    if isinstance(x,Fraction):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,dict):return {k:portable(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [portable(v) for v in x]
    return x

def sqrt_upper_float(x):
    value=math.sqrt(float(x))
    for _ in range(8):
        if f(value)**2>=x:return value
        value=math.nextafter(value,math.inf)
    raise ArithmeticError('FLOAT_DISPLAY_BOUND')

def main():
    begin=time.process_time();wall=time.perf_counter()
    own=Path(__file__).resolve().parent
    inputs,results,prior=map(Path,sys.argv[1:])
    protocol=json.loads((own/'PROTOCOL.json').read_text())
    freeze=json.loads((own/'EXECUTION_FREEZE.json').read_text())
    for record in freeze['files']:assert sha(own/record['path'])==record['sha256']
    assert sha(prior/'RESULT.json')==protocol['prior_scalar_result_SHA256']
    assert sha(prior/'EXECUTION_FREEZE.json')==protocol['prior_scalar_freeze_SHA256']
    helper=own.parent/'diagnosis_matched_numpy_review_v1/independent_audit.py'
    assert sha(helper)==protocol['statistics_helper_SHA256']
    sys.path.insert(0,str(helper.parent))
    from independent_audit import statistics
    previous=json.loads((prior/'RESULT.json').read_text())
    by_key={(x['case'],x['domain']):x for x in previous['records']}
    rows_out=[]
    for case in protocol['cases']:
        with np.load(inputs/case['case']/'COMMON_REPAIR_INPUTS.npz',allow_pickle=False) as bank:
            H,T,W=bank['H'],bank['T'],bank['source_weight']
        assert hashlib.sha256(H.tobytes()).hexdigest()==case['H_SHA256']
        assert hashlib.sha256(T.tobytes()).hexdigest()==case['T_SHA256']
        G,N=statistics(H,T)
        gram2=sum(x*x for row in G for x in row)
        for domain,rows in [('full',tuple(range(10))),('row',(case['row'],))]:
            name=domain+'_NumPy_PGD';folder=results/case['case']
            assert sha(folder/(name+'.npz'))==case['candidate_SHA256'][domain]
            assert sha(folder/(name+'.json'))==case['metadata_SHA256'][domain]
            with np.load(folder/(name+'.npz'),allow_pickle=False) as bank:
                D,edited=bank['continuous_delta'],bank['classifier_weight']
            meta=json.loads((folder/(name+'.json')).read_text())
            eta=meta['fit']['lr']
            scalars=by_key[case['case'],domain]['direct_answer_independent_bound']
            assert norm2(D)==rational(scalars['exact_D_norm2'])
            N2=sum(x*x for row in rows for x in N[row])
            distance=distance_bound(scalars,case['R'],eta,gram2,N2)
            dot=distance['exact_D_gradient_inner_product']
            assert dot*dot<=norm2(D)*rational(scalars['exact_gradient_norm2'])
            expected=W.copy()
            expected[list(rows)]=(W[list(rows)].astype(np.float64)+D).astype(np.float32)
            assert expected.tobytes()==edited.tobytes()
            cells=rounding_cells(W,D,edited,rows,case['R'],distance['distance2_upper'])
            rows_out.append({'case':case['case'],'domain':domain,'existing_step':1024,
                'distance':distance,'distance_upper_float':sqrt_upper_float(distance['distance2_upper']),
                'cells':cells,'candidate_head_SHA256':hashlib.sha256(edited.tobytes()).hexdigest(),
                'direct_solution_read':False,'direct_optimal_multiplier_read':False,
                'quality_evaluation_claimed':False,'earliest_accepted_stop':None})
    result={'schema':'hepta.wsp.quantized_stopping_readonly.v1','at_utc':datetime.now(timezone.utc).isoformat(),
        'records':rows_out,'proved_cases':sum(x['cells']['all_editable_cells_proved'] for x in rows_out),
        'cases':6,'new_optimizer_updates':0,'new_direct_solves':0,'new_model_calls':0,
        'new_test_array_reads':0,'reused_sealed_exact_gradient_scalar_sets':6,
        'new_exact_gradient_evaluations':0,'new_exact_Gram_N_rebuilds':3,
        'fixed_sqrt_fractional_bits':192,'threshold_chosen':None,'cadence_chosen':None,
        'counterfactual_early_stop_or_speedup_claimed':False,
        'CPU_seconds':time.process_time()-begin,'wall_seconds':time.perf_counter()-wall}
    output=own/'RESULT.json';assert not output.exists()
    output.write_text(json.dumps(portable(result),indent=2)+'\n')
    print(json.dumps({'proved_cases':result['proved_cases'],'distance_upper':[x['distance_upper_float'] for x in rows_out],
        'minimum_shrunken_cell_margin':[float(x['cells']['minimum_margin_after_two_F64_roundings']) for x in rows_out],
        'CPU_seconds':result['CPU_seconds'],'new_updates':0}))

if __name__=='__main__':main()
