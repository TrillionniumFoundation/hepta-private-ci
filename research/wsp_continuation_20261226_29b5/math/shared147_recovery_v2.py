"""Recovered E6 TRAIN shared-head analysis after executor loss.

This second computation is explicitly counted separately. All conclusions use
exact rational checks; an LP status is only a numerical proposal.
"""
from fractions import Fraction as F
from pathlib import Path
import argparse,gzip,hashlib,io,json,math,struct,time,zipfile
import numpy as np
from scipy.optimize import linprog
from sympy import Matrix
from sympy.polys.matrices import DomainMatrix

ARCHIVE_PIN=(1080062,'c8a335587e30959f6bd02e75f6bc98d91c7a28500131e03c27b82fd65fed2c65')
Q_PIN=(231922,'e89958ebd9a79f5ad3e983ddb91390307a61c2f00669ea8e1b8674f60bb9b3eb')
DIM=147

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def wf(v):return {'numerator':str(v.numerator),'denominator':str(v.denominator)}
def finite(h,width):
    raw=bytes.fromhex(h);need(len(raw)==8*width,'F64_WIDTH')
    values=struct.unpack('<'+'d'*width,raw);need(all(np.isfinite(x) for x in values),'FINITE')
    return tuple(F(x) for x in values)

def load(path):
    raw=path.read_bytes();need((len(raw),hashlib.sha256(raw).hexdigest())==ARCHIVE_PIN,'ARCHIVE_PIN')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.testzip() is None,'ZIP_CRC');names=z.namelist()
        def one(suffix):
            hits=[n for n in names if n.endswith(suffix)];need(len(hits)==1,'ONE_MEMBER:'+suffix)
            return z.read(hits[0])
        qr=one('data_q1/Q_TARGET_HALFSPACES.private.json')
        need((len(qr),hashlib.sha256(qr).hexdigest())==Q_PIN,'Q_PIN')
        q=json.loads(qr);term=json.loads(one('data_q1/TERMINAL_TARGETS.private.json'));bank={}
        for n in sorted(names):
            if '/data_q1/private_feature_bank/' in '/'+n and n.endswith('.jsonl.gz'):
                for line in gzip.decompress(z.read(n)).splitlines():
                    row=json.loads(line);key=row['feature_ref'];need(key not in bank,'UNIQUE_FEATURE')
                    h=finite(row['hidden49_f64le_hex'],49);s=finite(row['base_scores6_f64le_hex'],6)
                    need(h[-1]==1 and all(-1<=v<=1 for v in h[:-1]),'TANH_BIAS')
                    original=min(row['legal'],key=lambda a:(-s[a],a))
                    need(original==row['original_action'],'SAVED_ACTION_REPLAY')
                    bank[key]={'h':h,'scores':s,'legal':row['legal'],'original':original}
        need((len(bank),len(q),len(term))==(1386,91,286),'EXACT_SOURCE_SCOPE')
        return bank,q+term,pin(raw)

def construct(bank,targets,tick,protect=True):
    changed={r['feature_ref']:r for r in targets if r['tick']==tick}
    need(len(changed)==sum(r['tick']==tick for r in targets),'ONE_TARGET_PER_PHYSICAL')
    rows=[];fixed=[]
    for key in sorted(bank if protect else changed):
        item=bank[key];target=changed[key]['target'] if key in changed else item['original']
        h,s=item['h'],item['scores'];need(target in item['legal'],'LEGAL_TARGET')
        for other in item['legal']:
            if other==target:continue
            terms=[]
            if target in (1,2,3):terms.extend((49*(target-1)+j,v) for j,v in enumerate(h) if v)
            if other in (1,2,3):terms.extend((49*(other-1)+j,-v) for j,v in enumerate(h) if v)
            rhs,strict=s[other]-s[target],other<target
            meta={'feature_ref':key,'target':target,'competitor':other,'strict':strict,'changed':key in changed}
            if not terms:
                if not (0>rhs if strict else 0>=rhs):fixed.append({**meta,'rhs':wf(rhs)})
            else:rows.append({'terms':terms,'rhs':rhs,**meta})
    return rows,fixed,len(changed)

def dense(rows):
    A=np.zeros((len(rows),DIM));b=np.empty(len(rows))
    for i,r in enumerate(rows):
        for j,v in r['terms']:A[i,j]+=float(v)
        b[i]=float(r['rhs'])
    return A,b

def primal(rows,point):
    delta=tuple(F(float(v)) for v in point);failures=[];least=None
    for i,r in enumerate(rows):
        slack=sum((v*delta[j] for j,v in r['terms']),F())-r['rhs']
        least=slack if least is None else min(slack,least)
        if slack<0 or (r['strict'] and slack<=0):failures.append(i)
    return {'all_original_strict_and_weak_constraints_satisfied':not failures,'failed_indices':failures,
            'minimum_original_slack':wf(least or F()),'exact_delta_norm_squared':wf(sum((v*v for v in delta),F())),
            'delta_f64le_hex':struct.pack('<'+'d'*DIM,*point).hex()}

def exact_dual(rows,point):
    weights=[F(max(0.,float(v))) for v in point];residual=[F()]*DIM;rhs=F();support=[]
    for i,(r,v) in enumerate(zip(rows,weights)):
        if not v:continue
        support.append({'row_index':i,'lambda':wf(v)});rhs+=v*r['rhs']
        for j,a in r['terms']:residual[j]+=v*a
    norm2=sum((v*v for v in residual),F());absolute=rhs>0 and norm2==0
    lower=rhs*rhs/norm2 if rhs>0 and norm2 else None
    return {'nonnegative_dual_checked':all(v>=0 for v in weights),'support':support,'rhs_dot_lambda':wf(rhs),
            'transpose_residual_norm_squared':wf(norm2),'all_radius_infeasible_exactly':absolute,
            'necessary_delta_norm_squared_lower_bound':None if lower is None else wf(lower),
            'radius_one_excluded_in_original_weak_relaxation':absolute or (lower is not None and lower>1),
            'necessary_radius_display':None if lower is None else float(lower)**.5}

def null_ray(rows,support):
    indices=[r['row_index'] for r in support];vectors=[dict(rows[i]['terms']) for i in indices];eq=[]
    for j in range(DIM):
        v=[a.get(j,F()) for a in vectors]
        if not any(v):continue
        den=math.lcm(*(a.denominator for a in v));line=[a.numerator*(den//a.denominator) for a in v]
        div=math.gcd(*line);eq.append([a//div for a in line])
    null=DomainMatrix.from_Matrix(Matrix(eq)).nullspace().to_Matrix();proofs=[]
    for k in range(null.rows):
        vals=[F(int(null[k,i])) for i in range(null.cols)]
        if all(v<=0 for v in vals):vals=[-v for v in vals]
        if not all(v>=0 for v in vals) or not any(vals):continue
        den=sum(vals,F());vals=[v/den for v in vals];residual=[F()]*DIM;rhs=F()
        for i,v in zip(indices,vals):
            rhs+=rows[i]['rhs']*v
            for j,a in rows[i]['terms']:residual[j]+=a*v
        need(all(v==0 for v in residual),'EXACT_NULL')
        if rhs>0:proofs.append({'nonnegative':True,'transpose_residual_exactly_zero':True,
            'rhs_dot_lambda':wf(rhs),'rhs_dot_lambda_display':float(rhs),
            'support':[{'row_index':i,'lambda':wf(v)} for i,v in zip(indices,vals) if v],
            'all_radius_infeasible_exactly':True})
    return {'equations':len(eq),'dual_support':len(indices),'basis_rows':null.rows,'positive_proofs':proofs}

def solve(rows):
    A,b=dense(rows);start=time.perf_counter()
    weak=linprog(np.zeros(DIM),A_ub=-A,b_ub=-b,bounds=[(None,None)]*DIM,method='highs')
    out={'weak_feasibility_status':int(weak.status),'weak_feasibility_message':weak.message,
         'constraints':len(rows),'coordinates':DIM,'LP_calls':1}
    if weak.success:
        out['weak_solution_exact_check']=primal(rows,weak.x)
        b2=b+np.array([2.**-20 if r['strict'] else 0. for r in rows])
        strong=linprog(np.zeros(DIM),A_ub=-A,b_ub=-b2,bounds=[(None,None)]*DIM,method='highs')
        out['LP_calls']+=1
        out['sufficient_margin_search']={'strict_margin':'1/1048576','status':int(strong.status),
              'exact_check':primal(rows,strong.x) if strong.success else None}
    else:
        d=linprog(-b,A_ub=np.ones((1,len(rows))),b_ub=np.ones(1),A_eq=A.T,b_eq=np.zeros(DIM),
                  bounds=(0.,None),method='highs');out['LP_calls']+=1;out['dual_status']=int(d.status)
        if d.success:
            out['exact_dual']=exact_dual(rows,d.x)
            out['exact_nullspace']=null_ray(rows,out['exact_dual']['support'])
    out['wall_seconds']=time.perf_counter()-start
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument('--archive',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();need(not a.output.exists(),'NEW_OUTPUT');start,cpu=time.perf_counter(),time.process_time()
    bank,targets,source=load(a.archive);cases=[]
    for tick in range(7):
        rows,fixed,changed=construct(bank,targets,tick)
        case={'tick':tick,'changed_rows':changed,'protected_rows':len(bank)-changed,
              'fixed_terminal_obstructions':fixed,'variable_halfspaces':len(rows)}
        if not fixed:case['solve']=solve(rows)
        cases.append(case)
        print(json.dumps({'tick':tick,'fixed_obstruction_edges':len(fixed),'constraints':len(rows),
                          'solve_status':case.get('solve',{}).get('weak_feasibility_status')}),flush=True)
    result={'schema':'hepta.wsp.shared147.recovery-v2','archive':source,'source_script':pin(Path(__file__).read_bytes()),
            'cases':cases,'lost_first_computation_CPU_seconds':7.034226258,'lost_first_null_ray_CPU_seconds':4.42350419,
            'repeat_reason':'Executor filesystem reset destroyed unpublished first-run files.',
            'scope':'Saved-score-anchor ideal affine head on positive baseline TRAIN support.',
            'actual_BLAS_infeasibility_claimed':False,'new_model_forwards':0,'new_PMF_calls':0,'TEST_reads':0,'checkpoint_writes':0,
            'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-start}
    need(pin(a.archive.read_bytes())==source,'ARCHIVE_UNCHANGED_AFTER')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'output':str(a.output),'CPU_seconds':result['CPU_seconds']}),flush=True)

if __name__=='__main__':main()
