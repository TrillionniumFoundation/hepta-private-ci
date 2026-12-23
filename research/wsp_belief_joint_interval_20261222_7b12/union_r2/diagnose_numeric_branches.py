"""Re-solve only the eight unresolved development LPs, retaining original results."""
import run_union_r2_v2 as R
from pathlib import Path
import json
import time
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, eye, hstack, vstack
from r2_contract_v2 import inward_body, parameter_contract, saved_feature_validation

ROOT = Path('/home/qian-qi/hepta-belief-joint-7b12-union-r2')
ORIGINAL = ROOT/'run_002'
OUTPUT = ROOT/'numeric_diagnostic_001'
DEVELOPMENT = Path('/home/qian-qi/hepta-belief-joint-7b12-v1.verified/full_scientific_evidence/development')
PARENT = DEVELOPMENT.parent/'candidates/parent.f64le'


def main():
    cpu, wall = time.process_time(), time.perf_counter()
    previous = [json.loads(p.read_text()) for p in sorted((ORIGINAL/'attempts').glob('branch_*.json'))]
    assert len(previous) == 128
    unresolved = [x for x in previous if x['status'] == 4]
    assert [x['ordinal'] for x in unresolved] == [10,14,26,30,42,46,58,62]
    original_protocol = json.loads((ORIGINAL/'R2_PROTOCOL_BEFORE_SOLVER.json').read_text())
    for path, expected in original_protocol['allowed_inputs'].items():
        assert R.pin(Path(path).read_bytes()) == expected
    rows, parent, phi, target, alternatives, multi, sources = R.prepare(DEVELOPMENT,PARENT)
    OUTPUT.mkdir(exist_ok=False)
    options = dict(R.LP_OPTIONS, presolve=False)
    protocol = {'schema':'hepta.wsp.union-r2-numeric-diagnostic.v1',
        'original_result':R.pin((ORIGINAL/'SUMMARY.json').read_bytes()),
        'original_protocol':R.pin((ORIGINAL/'R2_PROTOCOL_BEFORE_SOLVER.json').read_bytes()),
        'source':R.pin(Path(__file__).read_bytes()),'inputs':sources,
        'unresolved_ordinals':[x['ordinal'] for x in unresolved],
        'objective_and_constraints_unchanged':True,'method':'highs-ds','options':options,
        'maximum_additional_LP_calls':8,'additional_saved_feature_parent_head_matvecs':466,
        'full_original_Actor_forwards':0,'confirmation_records_read':0,'gradient_steps':0,
        'retains_original_attempts':True,'solver_tolerance_is_acceptance':False}
    R.save(OUTPUT/'PROTOCOL_BEFORE_SOLVER.json',protocol)
    n,d=phi.shape
    P,N,D=csr_matrix(phi),eye(n,format='csr'),eye(d,format='csr')
    base=vstack([hstack([P,-N,csr_matrix((n,d))]),hstack([-P,-N,csr_matrix((n,d))]),
                 hstack([D,csr_matrix((d,n)),-D]),hstack([-D,csr_matrix((d,n)),-D])],format='csr')
    rhs_base=np.r_[target,-target,np.zeros(2*d)]
    objective=np.r_[np.zeros(d),np.full(n,1/n),np.full(d,R.REGULARIZER/d)]
    bounds=[(-float(R.BOX),float(R.BOX))]*d+[(0,None)]*(n+d)
    results=[]
    for attempt in unresolved:
        choices=dict(zip(multi,attempt['choices']))
        selected=[branches[choices.get(i,0)] for i,branches in enumerate(alternatives)]
        A=np.asarray([a for branch in selected for a in branch['a']])
        b=np.asarray([b for branch in selected for b in branch['b']])
        matrix=vstack([base,hstack([csr_matrix(A),csr_matrix((len(b),n+d))])],format='csr')
        tc,tw=time.process_time(),time.perf_counter()
        fit=linprog(objective,A_ub=matrix,b_ub=np.r_[rhs_base,b],bounds=bounds,method='highs-ds',options=options)
        row={'ordinal':attempt['ordinal'],'status':int(fit.status),'success':bool(fit.success),
             'message':fit.message,'cpu_seconds':time.process_time()-tc,'wall_seconds':time.perf_counter()-tw,
             'source_objective':float(fit.fun) if fit.fun is not None else None}
        if fit.success:
            body=inward_body(parent,fit.x[:d])
            name='candidate_branch_'+str(attempt['ordinal']).zfill(3)+'.f64le'
            row['candidate']={'relative_path':name,**R.save(OUTPUT/name,body.tobytes())}
            row['parameter_contract']=parameter_contract(parent,body)
            row['saved_feature_validation']=saved_feature_validation(parent,body,rows)
            row['body_is_parent']=bool(np.array_equal(body.view('<u8'),parent.view('<u8')))
        results.append(row)
        R.save(OUTPUT/('branch_'+str(attempt['ordinal']).zfill(3)+'.json'),row)
    result={'status':'completed','LP_calls':len(results),'results':results,
            'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall,
            'saved_feature_preparation_parent_head_matvecs':466,
            'saved_feature_validation_head_matvecs':2*466*sum(x['success'] for x in results),
            'full_original_Actor_forwards':0,'confirmation_records_read':0,'gradient_steps':0,
            'status_counts':{str(s):sum(x['status']==s for x in results) for s in sorted(set(x['status'] for x in results))},
            'infeasibility_is_exact_certificate':False,'automatic_adoption':False}
    R.save(OUTPUT/'SUMMARY.json',result)
    print(R.canonical(result),flush=True)

if __name__=='__main__':
    main()
