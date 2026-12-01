"""Exact Farkas witness for one failed, fixed proposal; never produces weights."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy import sparse
from scipy.optimize import linprog


def solve_exact(matrix, rhs):
    rows = [[F(float(x)) for x in row]+[F(y)] for row,y in zip(matrix,rhs)]
    columns = len(rows[0])-1
    pivot_rows = []
    active = 0
    for column in range(columns):
        pivot = next((i for i in range(active,len(rows)) if rows[i][column]),None)
        assert pivot is not None, 'Dependent extracted dual support is not reconstructed heuristically'
        rows[active],rows[pivot] = rows[pivot],rows[active]
        coefficient = rows[active][column]
        rows[active] = [v/coefficient for v in rows[active]]
        for i,row in enumerate(rows):
            if i != active and row[column]:
                coefficient = row[column]
                rows[i] = [v-coefficient*w for v,w in zip(row,rows[active])]
        pivot_rows.append(active);active += 1
    assert all(any(row[:columns]) or row[-1] == 0 for row in rows)
    return [rows[i][-1] for i in pivot_rows]


def run(output):
    started = time.process_time()
    original = json.loads((output/'RESULT.json').read_text())
    assert original['solver_status'] == 2 and original['no_checkpoint_produced']
    with np.load(output/'CONSTRAINTS.private.npz',allow_pickle=False) as a:
        H,lo,hi = a['H'].copy(),a['lower'].copy(),a['upper'].copy()
    up,down = np.flatnonzero(np.isfinite(hi)),np.flatnonzero(np.isfinite(lo))
    A = np.r_[H[up],-H[down]];b = np.r_[hi[up],-lo[down]]
    sparse_a = sparse.hstack((sparse.csr_matrix(A),-sparse.csr_matrix(np.ones((len(A),1)))),format='csr')
    solution = linprog(np.r_[np.zeros(49),1.],A_ub=sparse_a,b_ub=b,
        bounds=[(None,None)]*49+[(0,None)],method='highs-ds',
        options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9,'time_limit':120.})
    summary = {'schema':'hepta-B49-fixed-cell-Farkas-attempt-v1','phaseI_success':bool(solution.success),'phaseI_status':int(solution.status),'phaseI_message':str(solution.message),'new_weight_candidates':0,'new_worlds':0,'original_edit_result_sha256':hashlib.sha256((output/'RESULT.json').read_bytes()).hexdigest(),'protocol_sha256':hashlib.sha256((Path(__file__).parent/'FARKAS_PROTOCOL.json').read_bytes()).hexdigest(),'exact_certificate_verified':False}
    if solution.success and solution.fun > 0:
        support = np.flatnonzero(-solution.ineqlin.marginals > 0)
        system = np.vstack((A[support].T,np.ones(len(support))))
        lambdas = solve_exact(system,[0]*49+[1])
        assert all(x >= 0 for x in lambdas) and sum(lambdas,F(0)) == 1
        normals = [sum((weight*F(float(A[i,j])) for weight,i in zip(lambdas,support)),F(0)) for j in range(49)]
        gap = sum((weight*F(float(b[i])) for weight,i in zip(lambdas,support)),F(0))
        assert all(x == 0 for x in normals) and gap < 0
        witness = []
        target = original['target']; target_witness = None
        for idx,weight in zip(support,lambdas):
            global_state = int(up[idx] if idx < len(up) else down[idx-len(up)])
            side = 'upper' if idx < len(up) else 'lower'
            row = {'constraint_row':int(idx),'global_state':global_state,'side':side,'bound_hex':float(b[idx]).hex(),'lambda_exact':str(weight)}
            witness.append(row)
            if global_state == target['global_state'] and weight > 0:target_witness=(int(idx),weight)
        assert target_witness is not None
        ti,tw = target_witness
        other_sum = gap-tw*F(float(b[ti]))
        # For desired5 the target is -H beta <= -t-margin; for desired4 it is +H beta <= -t-margin.
        boundary = other_sum/tw if target['desired'] == 5 else -other_sum/tw
        certificate = {'schema':'hepta-exact-dyadic-Farkas-v1','constraint_archive_sha256':hashlib.sha256((output/'CONSTRAINTS.private.npz').read_bytes()).hexdigest(),'target':target,'witnesses':witness,'lambda_sum_exact':'1','weighted_normals_exact':['0']*49,'weighted_bound_exact':str(gap),'target_affine_bound':{'side':'upper' if target['desired']==5 else 'lower','value_exact':str(boundary),'value_display':float(boundary),'strictly_excludes_zero_crossing':bool(boundary < 0 if target['desired']==5 else boundary > 0)},'scope':'fixed safe connected-component dyadic proposal only; not all safe policy unions'}
        (output/'FARKAS_CERTIFICATE.private.json').write_text(json.dumps(certificate,indent=2)+'\n')
        summary.update(exact_certificate_verified=True,phaseI_objective=float(solution.fun),support_rows=len(support),weighted_bound_exact=str(gap),weighted_bound_display=float(gap),target_affine_bound=certificate['target_affine_bound'],certificate_sha256=hashlib.sha256((output/'FARKAS_CERTIFICATE.private.json').read_bytes()).hexdigest())
        np.savez_compressed(output/'PHASE_I.private.npz',support=support,numeric_dual=-solution.ineqlin.marginals[support],phaseI_logit_solution=solution.x)
    summary['cpu_seconds']=time.process_time()-started
    (output/'FARKAS_RESULT.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary),flush=True)


if __name__=='__main__':
    run(Path(sys.argv[1]))
