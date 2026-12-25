"""Find an inclusion-minimal fixed-weight subcertificate, with explicit robustness."""
import os
for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[variable] = '1'
import io
import json
import math
import resource
import sys
import time
import zipfile
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def freeze():
    build = c.load(HERE/'BUILD_RECEIPT.json')
    p = dict(schema='hepta-policy159-fixed-weight-subcertificate-contract-v1',
        source=c.pin(c.read(Path(__file__))),input=build['input'],input_path=build['input_local_path'],
        execution=c.pin(c.read(HERE/'LOCAL_EXECUTION_RECEIPT.json')),verification=c.pin(c.read(HERE/'INDEPENDENT_VERIFICATION.json')),
        robustness_per_continuation_score='1/1048576',
        prefix_order='decreasing exact saved nonnegative dual weight, ascending original row tie',
        stopping='first exact robust prefix; repeatedly attempt deletions in reverse original prefix order until no deletion succeeds',
        weights='unchanged saved dual coefficients; no reoptimization',
        diagnostic_coordinate='RN_F64(2*learned posterior-1) only; evaluate old full and selected dual, no model fitting',
        minimality='inclusion-minimal for inherited fixed weights and chosen robustness; not globally minimum cardinality',
        output='/tmp/wsp-policy159-sparse-certificate-7b12-v1')
    c.save(HERE,'SPARSE_CERTIFICATE_PROTOCOL.json',p)


def run():
    started = time.process_time()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(120,140))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    import numpy as np
    p = c.load(HERE/'SPARSE_CERTIFICATE_PROTOCOL.json')
    c.read(Path(__file__),p['source'])
    execution = c.load(HERE/'LOCAL_EXECUTION_RECEIPT.json',p['execution'])
    verification = c.load(HERE/'INDEPENDENT_VERIFICATION.json',p['verification'])
    with zipfile.ZipFile(io.BytesIO(c.read(Path(execution['output'])/'work/QP_EVIDENCE.private.zip',execution['artifacts']['QP_EVIDENCE.private.zip']))) as archive:
        weights = [F(float(v)) for v in np.frombuffer(archive.read('CLOSURE_LAMBDA.f64le'),dtype='<f8')]
    with zipfile.ZipFile(io.BytesIO(c.read(Path(p['input_path']),p['input']))) as archive:
        meta = json.loads(archive.read('META.json'))
        with np.load(io.BytesIO(archive.read('ARRAYS.npz')),allow_pickle=False) as z:
            data = {key:z[key] for key in z.files}
    radius = F(meta['risk_protocol']['fit']['radius'])
    epsilon = F(p['robustness_per_continuation_score'])
    phi = [[F(float(v)) for v in row] for row in data['phi']]
    rows = []
    for i,(n,a,b) in enumerate(zip(data['row'],data['winner'],data['other'])):
        n,a,b = int(n),int(a),int(b)
        beta = F(float(data['base'][n,b]))-F(float(data['base'][n,a]))
        variable = [(action-1,sign) for action,sign in ((a,1),(b,-1)) if action in (1,2,3)]
        rows.append((n,a,b,beta,variable))
    order = sorted((i for i,w in enumerate(weights) if w>0),key=lambda i:(-weights[i],i))
    def modify(vector,beta,total,i,sign):
        n,a,b,rhs,variable = rows[i]
        weight = sign*weights[i]
        out = vector.copy()
        for block,direction in variable:
            for j in range(53):
                out[block*53+j] += weight*direction*phi[n][j]
        return out,beta+weight*rhs,total+weight*len(variable)
    def qualifies(vector,beta,total):
        robust = beta-epsilon*total
        norm2 = sum((v*v for v in vector),F(0))
        return robust>0 and robust*robust>radius*radius*norm2
    vector,beta,total = [F(0)]*159,F(0),F(0)
    selected=[]
    for i in order:
        vector,beta,total = modify(vector,beta,total,i,1)
        selected.append(i)
        if qualifies(vector,beta,total):
            break
    assert qualifies(vector,beta,total)
    first_prefix = len(selected)
    deletion_queries = 0
    passes = 0
    while True:
        removed = 0;passes += 1
        for i in list(reversed(selected)):
            proposal = modify(vector,beta,total,i,-1)
            deletion_queries += 1
            if qualifies(*proposal):
                vector,beta,total = proposal
                selected.remove(i);removed += 1
        if not removed:
            break
    assert all(not qualifies(*modify(vector,beta,total,i,-1)) for i in selected)
    norm2 = sum((v*v for v in vector),F(0))
    def new_coordinate(ids,old_beta,old_norm2):
        g = [F(0)]*3
        for i in ids:
            n,a,b,rhs,variable = rows[i]
            z = F(float(2*F(meta['posterior'][n])-1))
            for block,sign in variable:
                g[block] += weights[i]*sign*z
        norm = old_norm2+sum((v*v for v in g),F(0))
        return dict(still_excludes_original_radius=old_beta>0 and old_beta*old_beta>radius*radius*norm,
            necessary_radius_squared=str(old_beta*old_beta/norm),necessary_radius_display=math.sqrt(float(old_beta*old_beta/norm)))
    full_diagnostic = new_coordinate(order,F(verification['exact_beta']),F(verification['exact_combined_norm_squared']))
    selected_diagnostic = new_coordinate(selected,beta,norm2)
    witnesses = [dict(constraint=i,coefficient=str(weights[i]),origin=meta['origins'][rows[i][0]],
        teacher=rows[i][1],competitor=rows[i][2],rhs=str(rows[i][3])) for i in selected]
    output = Path(p['output']);output.mkdir(parents=True,exist_ok=False)
    witness_pin = c.save(output,'WITNESS.private.json.gz',dict(rows=witnesses,vector=[str(x) for x in vector],
        beta=str(beta),error_weight=str(total),input=p['input']))
    report = dict(schema='hepta-policy159-fixed-weight-subcertificate-v1',completed=True,
        protocol=c.pin(c.read(HERE/'SPARSE_CERTIFICATE_PROTOCOL.json')),original_nonzero_dual_rows=len(order),
        first_robust_prefix=first_prefix,deletion_queries=deletion_queries,passes=passes,selected_constraints=len(selected),
        final_single_deletion_verifications=len(selected),
        selected_states=len(set(rows[i][0] for i in selected)),selected_worlds=len(set(meta['origins'][rows[i][0]][0] for i in selected)),
        exact_beta=str(beta),exact_norm_squared=str(norm2),exact_error_weight=str(total),
        robustness_per_continuation_score=str(epsilon),exact_robust_radius_excluded=True,
        necessary_radius_display=math.sqrt(float(beta*beta/norm2)),
        full_dual_after_posterior_coordinate=full_diagnostic,selected_dual_after_posterior_coordinate=selected_diagnostic,
        private_witness=witness_pin,minimality=p['minimality'],new_QP=0,new_model_parameters=0,
        new_model_forwards=0,new_gradients=0,new_worlds=0,CPU_seconds=time.process_time()-started)
    c.save(HERE,'SPARSE_CERTIFICATE_RESULT.json',report)
    print(c.encoded(report).decode())


if __name__ == '__main__':
    if sys.argv[1:] == ['--freeze']:
        freeze()
    elif sys.argv[1:] == ['--run']:
        run()
    else:
        raise SystemExit('choose --freeze or --run')
