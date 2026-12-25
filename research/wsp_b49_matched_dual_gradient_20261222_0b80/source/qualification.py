"""Fixed tiny engineering qualification, before any real payload admission."""
from fractions import Fraction as F
import struct
from bounded_io import need
from body_geometry import serialize,check
from matched_system import inward_guard
from matched_dual_apg import propose,propose_qualification


def run(np,work,budget,scope,forbidden_paths,shared_ledger):
    need(not any(path in scope.reads for path in forbidden_paths),'real payload whitelist remains empty')
    tests=[];gradient_ledger={};total_gradients=0
    partial=dict(tests=tests,tiny_ledger=gradient_ledger,optimizer_calls_started=0,
        optimizer_calls_returned=0,tiny_full_gradients_validated=0,complete=False)
    shared_ledger['qualification']=partial
    fixtures=[([[1.]],[1.],[0.],[1.],F(1,2)),
              ([[-1.]],[1.],[0.],[-1.],F(1,2)),
              ([[1.,0.],[0.,1.]],[1.,1.],[0.,0.],[1.,1.],F(1)),
              ([[1.],[1.]],[1.,1.],[0.],[1.],F(1,2))]
    for case,(a,b,p,opt,opt_value) in enumerate(fixtures):
        budget();rows=len(a);dimension=len(p);seen=0
        def record(row):
            nonlocal seen
            seen+=1
            need(row['iteration']==seen and row['all_rows']==rows
                 and row['candidate_chosen'] is False,'complete tiny trace order')
        partial['optimizer_calls_started']+=1
        result=propose_qualification(case,np.asarray(a,dtype=np.float64),np.asarray(b,dtype=np.float64),
            np.asarray(p,dtype=np.float64),np,budget,record,gradient_ledger)
        partial['optimizer_calls_returned']+=1
        need(result['complete'] is True and seen==256,'tiny fixed iteration completion')
        x=[F.from_float(float.fromhex(s)) for s in result['point']]
        lam=[F.from_float(float.fromhex(s)) for s in result['multipliers']]
        need(all(v>=0 for v in lam),'tiny nonnegative dual words')
        u=[sum(F.from_float(a[i][j])*lam[i] for i in range(rows)) for j in range(dimension)]
        rhs=[F.from_float(b[i])-sum(F.from_float(a[i][j])*F.from_float(p[j])
             for j in range(dimension)) for i in range(rows)]
        dual=sum(l*r for l,r in zip(lam,rhs))-sum(v*v for v in u)/2
        squared_error=sum((v-F.from_float(w))**2 for v,w in zip(x,opt))
        stationarity_error=sum((x[j]-F.from_float(p[j])-u[j])**2 for j in range(dimension))
        need(0<=opt_value-dual<=F(1,1024) and squared_error<=F(1,256)
             and stationarity_error<=F(1,1<<80),'independent analytic optimum and exact dual check')
        counts=result['work']
        need(counts['gradients_validated']==256 and counts['gradient_row_visits_returned']==256*rows
             and counts['matrix_forward_returned']==257 and counts['matrix_transpose_returned']==257,
             'tiny complete operation accounting')
        total_gradients+=256
        partial['tiny_full_gradients_validated']=total_gradients
        tests.append(dict(name='analytic_projection_'+str(case),passed=True,rows=rows,dimension=dimension,
            exact_optimum=str(opt_value),dual_gap=str(opt_value-dual),point_squared_error=str(squared_error),
            actual_word_feasibility_not_assumed=True))
    result=finish(np,work,budget,scope,forbidden_paths,tests,gradient_ledger,total_gradients,partial)
    partial['complete']=True
    return result


def finish(np,work,budget,scope,forbidden_paths,tests,ledger,total_gradients,partial):
    parent=bytes(1568);point=[0.0.hex()]*49
    same=serialize(parent,point);geometry=check(parent,same,work)
    need(same==parent and geometry['actual_word_gate'],'toy zero editor preserves all bytes')
    tests.append(dict(name='zero_edit_geometry',passed=True))
    bad=bytearray(parent);bad[:8]=struct.pack('<d',-0.0)
    need(check(parent,bytes(bad),work)['protected147_exact'] is False,'signed-zero protected word rejection')
    tests.append(dict(name='protected_signed_zero_rejected',passed=True))
    far=point.copy();far[0]=1.0.hex()
    need(check(parent,serialize(parent,far),work)['exact_radius_pass'] is False,'original sphere not expanded')
    tests.append(dict(name='outside_original_ball_rejected',passed=True))
    g,e,_=inward_guard([F(0)]*49,work,budget)
    need(g==F(98,1<<53)+F(98,1<<1075) and e*2==g,'independent zero-parent guard formula')
    tests.append(dict(name='guard_formula',passed=True))
    empty=len(scope.opens)
    try:scope.audit('open',(forbidden_paths[0],'r',0))
    except ValueError:pass
    else:raise ValueError('qualification opened a scientific path')
    need(len(scope.opens)==empty,'rejected open did not enter whitelist')
    tests.append(dict(name='payload_not_admitted',passed=True))
    rejected_ledger={};partial['real_axis_rejection_ledger']=rejected_ledger
    partial['real_axis_rejection_call_started']=True
    result=propose('original_rhs',np.zeros((1,1),dtype=np.float64),np.zeros(1,dtype=np.float64),
        np.zeros(1,dtype=np.float64),np,budget,lambda _:None,rejected_ledger)
    partial['real_axis_rejection_call_returned']=True
    need(result['complete'] is False and result['work']['gradients_started']==0,'real entry refuses tiny axis')
    tests.append(dict(name='real_axis_guard',passed=True))
    budget()
    return dict(schema='hepta.b49-matched-dual-gradient-qualification.v1',passed=True,
        tests=tests,test_count=10,tiny_full_gradients=total_gradients,tiny_ledger=ledger,
        real_payload_reads=0,actual_head_calls=0,encoder_calls=0,LP_DP_PMF_calls=0,
        known_optima_checked_by_independent_exact_algebra=True)
