"""Exact stored-word conservation and one numerical expm consistency audit."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import scipy
from scipy.linalg import expm


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    root=Path(sys.argv[1])
    plan_raw=(root/'PLAN.json').read_bytes()
    assert sha(plan_raw)==sys.argv[2]
    plan=json.loads(plan_raw)
    for name,pin in plan['sources'].items():assert sha((root/name).read_bytes())==pin
    output=root/'output'
    output.mkdir()
    start=time.perf_counter()
    zero=expm(np.zeros((2,2)))
    assert np.array_equal(zero,np.eye(2))
    g=np.array([[-1.,1.],[1.,-1.]])
    e=np.exp(-1.)
    expected=np.array([[(1+e)/2,(1-e)/2],[(1-e)/2,(1+e)/2]])
    assert np.max(np.abs(expm(g*.5)-expected))<=1e-15
    assert sum(F.from_float(x) for x in g[0])==0
    (output/'CONTROLS.json').write_text(json.dumps({'passed':True,'checks':3})+'\n')
    p=Path(plan['checkpoint']['path'])
    before=p.stat();raw=p.read_bytes();after=p.stat()
    assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
    assert len(raw)==plan['checkpoint']['bytes'] and sha(raw)==plan['checkpoint']['sha256']
    model=json.loads(raw)
    core=model['core'];assert core['kind']=='full_distribution_ctmc'
    generators=core['generators'];assert set(generators)=={'-1','0','1'}
    records=[];arrays={};generator_records={}
    for drive,value in generators.items():
        a=np.array(value,dtype=np.float64)
        assert a.shape==(33,33) and np.isfinite(a).all()
        exact=[[F.from_float(float(x)) for x in row] for row in a]
        residual=[sum(row) for row in exact]
        offdiag=[exact[i][j] for i in range(33) for j in range(33) if i!=j]
        generator_records[drive]={'maximum_abs_row_sum':str(max(abs(x) for x in residual)),
            'row_sums':[str(x) for x in residual],'offdiagonal_nonnegative':min(offdiag)>=0,
            'positive_offdiagonal_counts':[sum(row[j]>0 for j in range(33) if j!=i) for i,row in enumerate(exact)],
            'largest_exact_exit_rate':str(max(sum(row[j] for j in range(33) if j!=i) for i,row in enumerate(exact))),
            'maximum_diagonal':float(np.max(np.diag(a)))}
        arrays['generator_'+drive]=a
    assert len(core['tables'])==12
    seen=set()
    for index,table in enumerate(core['tables']):
        drive=str(table['drive']);dt=table['dt'];key=(drive,dt)
        assert key not in seen and drive in generators and dt>0
        seen.add(key)
        stored=np.array(table['matrix'],dtype=np.float64)
        assert stored.shape==(33,33) and np.isfinite(stored).all()
        started=time.perf_counter();calculated=expm(arrays['generator_'+drive]*dt);elapsed=time.perf_counter()-started
        error=calculated-stored
        sums=[sum(F.from_float(float(x)) for x in row) for row in stored]
        maximum=float(np.max(np.abs(error)));row_l1=float(np.max(np.sum(np.abs(error),axis=1)))
        records.append({'index':index,'drive':drive,'dt':dt,'maximum_entry_error':maximum,
            'maximum_row_l1_error':row_l1,'numerically_consistent':maximum<=1e-10 and row_l1<=1e-9,
            'stored_nonnegative':bool(np.min(stored)>=0),'stored_min':float(np.min(stored)),
            'stored_max':float(np.max(stored)),'maximum_exact_row_sum_residual':str(max(abs(x-1) for x in sums)),
            'stored_row_sums':[str(x) for x in sums],'expm_seconds':elapsed})
        arrays[f'computed_{index}']=calculated;arrays[f'error_{index}']=error
    assert p.read_bytes()==raw
    np.savez_compressed(output/'NUMERICAL_ARRAYS.npz',**arrays)
    result={'schema':'hepta.fit53-ctmc-table-consistency.v1','plan_sha256':sha(plan_raw),
        'checkpoint_sha256':sha(raw),'generator_records':generator_records,'tables':records,
        'all_numeric_table_checks_passed':all(x['numerically_consistent'] for x in records),
        'exact_generator_row_zero':all(F(x['maximum_abs_row_sum'])==0 for x in generator_records.values()),
        'physical_constructor_verified':False,'external_environment_law_verified':False,
        'outward_expm_certificate':False,'model_calls':0,'gradient_updates':0,'parameter_edits':0,
        'numpy':np.__version__,'scipy':scipy.__version__,'inputs_unchanged':True,
        'wall_seconds':time.perf_counter()-start,'coordinates':model['coordinates'],
        'physical_annotations':core['physical']}
    (output/'RESULT.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'passed_numeric':result['all_numeric_table_checks_passed'],
        'exact_generator_row_zero':result['exact_generator_row_zero'],
        'max_entry_error':max(x['maximum_entry_error'] for x in records),
        'max_row_l1_error':max(x['maximum_row_l1_error'] for x in records),
        'wall_seconds':result['wall_seconds']}))


if __name__=='__main__':main()
