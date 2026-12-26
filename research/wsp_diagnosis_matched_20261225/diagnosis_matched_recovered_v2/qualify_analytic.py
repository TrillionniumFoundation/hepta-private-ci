"""New recovery-revision qualification; never recreates lost receipt bytes."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time
import traceback
import numpy as np
import matched_core as c
from execution_io import dump
import validation_contract as gate

def raw(H,T,D,rows):
    total=Fraction(0);by={r:a for r,a in zip(rows,D)}
    for h,t in zip(H,T):
        for j,y in enumerate(t):
            prediction=sum(c.fq(x)*v for x,v in zip(h,by[j])) if j in by else 0
            total+=(prediction-c.fq(y))**2
    return total/(2*len(H))

def fixtures():
    return [('isotropic',[[1,0,0],[0,1,0],[0,0,1]],[[3,1],[4,2],[1,3]],[[1,1,1],[1,1,1]],1,True),
     ('anisotropic',[[1,2,0],[0,1,3],[2,-1,0],[1,0,1]],[[1,2],[3,-1],[2,1],[1,4]],[[.3,.2,-.7],[-.5,.25,.6]],1,True),
     ('rank_deficient',[[1,2,0],[2,4,0],[0,0,0],[3,6,0]],[[1,2],[2,1],[3,4],[4,3]],[[.5,.25,.125],[.75,-.25,.5]],1,True),
     ('signed_features',[[-2,1],[1,-3],[2,2]],[[3,-2],[-1,4],[2,1]],[[.25,.5],[-.75,.125]],0,True),
     ('zero_features',[[0,0],[0,0]],[[1,2],[3,4]],[[1,1],[1,1]],1,True),
     ('zero_domain_N',[[1,0],[0,1]],[[1,0],[2,0]],[[1,1],[1,1]],1,True),
     ('unresolvable_F32',[[1,0],[0,1]],[[1e-7,2e-7],[3e-7,4e-7]],[[1048576,1048576],[1048576,1048576]],1,False),
     ('zero_source_cap',[[1,0],[0,1]],[[1,2],[3,4]],[[0,0],[0,0]],1,True)]

def qualify(path):
    assert not path.exists();start=time.process_time();wall=time.perf_counter()
    result={'qualified':False,'failure':None,'real_model_calls':0,'real_updates':0,'NumPy_synthetic_updates':0,'fixtures':[],
            'new_recovery_revision':True,'numpy':np.__version__,'source_SHA256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(c.__file__)]}}
    try:
        for name,h,t,w,row,expected in fixtures():
            H=np.array(h,dtype=np.float64);T=np.array(t,dtype=np.float64);W=np.array(w,dtype=np.float32);before=W.tobytes()
            stats=c.exact_statistics(H,T);info=c.shared_radius(W,stats,row);R=info['radius'];domains=[]
            for rows in [tuple(range(len(T[0]))),(row,)]:
                D,a=c.direct_solve(stats,rows,R);A,aa=c.numpy_adam_reference(stats,rows,R,32)
                result['NumPy_synthetic_updates']+=aa['updates'];d=[[c.fq(v) for v in ar] for ar in D]
                J=c.objective_exact(stats,D,rows);JA=c.objective_exact(stats,A,rows);assert J==raw(H,T,d,rows)
                if R:
                    LB=c.exact_dual_lower_bound(stats,D,rows,a['mu'],R)
                    assert LB<=J and LB<=JA and J-LB<=Fraction(1,1<<32)*max(1,stats['C_exact'])
                    step=Fraction(1,1<<20)
                    for i,r in enumerate(rows):
                        for j in range(stats['d']):
                            plus=[x.copy() for x in d];minus=[x.copy() for x in d];plus[i][j]+=step;minus[i][j]-=step
                            exact=(raw(H,T,plus,rows)-raw(H,T,minus,rows))/(2*step)
                            assert exact==sum(d[i][k]*stats['G_exact'][k][j] for k in range(stats['d']))-stats['N_exact'][r][j]
                else:LB=stats['C_exact'];assert J==JA==LB and aa['updates']==0
                DW,ds=c.serialize_candidate(W,D,rows,info);AW,ass=c.serialize_candidate(W,A,rows,info)
                match=c.matching_pair(R,ds,ass);assert match['qualified']==expected
                physical=None
                if R:
                    physical=c.exact_dual_lower_bound_radius2(stats,D,rows,a['mu'],info['physical_cap2_exact'])
                    assert physical<=raw(H,T,c.effective_delta_exact(W,DW,rows),rows)
                    assert physical<=raw(H,T,c.effective_delta_exact(W,AW,rows),rows)
                assert W.tobytes()==before
                domains.append({'rows':list(rows),'direct':a,'J':J,'Adam_J':JA,'LB':LB,'gap':J-LB,'physical_LB':physical,'match':match,'direct_serial':ds,'Adam_serial':ass})
            result['fixtures'].append({'name':name,'R':R,'domains':domains})
        def matrix(counts):
            a=[[0]*10 for _ in range(10)]
            for i,x in enumerate(counts):a[i][i]=x;a[i][(i+1)%10]=100-x
            return a
        source=matrix([80]*10)
        cases=[([80]*10,True,False),([81]+[80]*9,True,True),([78,83]+[80]*8,True,True),([77,84]+[80]*8,True,False),([81]+[80]*9,False,False)]
        for counts,eligible,expected in cases:assert gate.select(source,matrix(counts),eligible)['accepted']==expected
        assert gate.paired_changes([0,1,0,1],[1,1,1,1],[0,1,1,0])['source_correct_lost']==1
        result['gate_cases']=5;result['qualified']=True
    except BaseException as e:
        result['failure']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()};raise
    finally:
        result.update(CPU_seconds=time.process_time()-start,wall_seconds=time.perf_counter()-wall);dump(path,result)
        print(json.dumps({k:result[k] for k in ['qualified','failure','real_model_calls','NumPy_synthetic_updates','CPU_seconds','wall_seconds']}))

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);qualify(p.parse_args().out)
