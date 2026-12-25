"""Exact analysis of already saved small quadratic forms; no model imports or writes."""
from fractions import Fraction as F
import hashlib, io, json, math, os, resource, signal, time, zipfile
from pathlib import Path

import sys
if len(sys.argv)!=3:
    raise SystemExit('usage: reproduce_saved_quadratics.py RAW_RESULTS.zip NEW_OUTPUT_DIR')
ARCHIVE=Path(sys.argv[1]).resolve(strict=True)
HERE=Path(sys.argv[2]).resolve()
HERE.mkdir(parents=True,exist_ok=False)
EXPECTED='f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73'
START=time.monotonic()
CPU=time.process_time()
os.nice(15)
resource.setrlimit(resource.RLIMIT_CPU,(20,22))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
def alarm(*_):raise TimeoutError('60 second wall budget')
signal.signal(signal.SIGALRM,alarm)
signal.signal(signal.SIGXCPU,alarm)
signal.alarm(60)

def sha(b):return hashlib.sha256(b).hexdigest()
def check():
    if time.monotonic()-START>58 or time.process_time()-CPU>18:
        raise TimeoutError('cooperative analysis budget')
def frac(v):
    assert type(v) in (int,float) and math.isfinite(v) and abs(v)<1e20
    return F(v)
def pack(v):
    assert v.numerator.bit_length()<=32768 and v.denominator.bit_length()<=32768
    return {'numerator':str(v.numerator),'denominator':str(v.denominator),'float':float(v)}
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def mv(g,c):return [dot(row,c) for row in g]
def solve(a,b):
    n=len(b);m=[list(row)+[b[i]] for i,row in enumerate(a)]
    for k in range(n):
        check();assert m[k][k]!=0
        p=m[k][k];m[k]=[x/p for x in m[k]]
        for i in range(n):
            if i!=k:
                f=m[i][k];m[i]=[x-f*y for x,y in zip(m[i],m[k])]
    result['linear_system_solves_completed']+=1
    return [row[-1] for row in m]
def ldl(g):
    n=len(g);l=[[F(i==j) for j in range(n)] for i in range(n)];d=[]
    for j in range(n):
        check();dj=g[j][j]-sum((l[j][k]**2*d[k] for k in range(j)),F(0))
        assert dj>0,'saved Gram not exactly positive definite'
        d.append(dj)
        for i in range(j+1,n):
            l[i][j]=(g[i][j]-sum((l[i][k]*l[j][k]*d[k] for k in range(j)),F(0)))/dj
    assert all(sum((l[i][k]*d[k]*l[j][k] for k in range(n)),F(0))==g[i][j]
               for i in range(n) for j in range(n))
    result['exact_ldl_decompositions_completed']+=1
    return d
def objective(g,h,ys,n,c):return (dot(c,mv(g,c))-2*dot(h,c)+ys)/n
def optimum(g,h,lower,mask):
    active=[i for i in (6,7) if mask&(1<<(i-6))]
    free=[i for i in range(8) if i not in active]
    c=[F(0)]*8
    for i in active:c[i]=lower
    a=[[g[i][j] for j in free] for i in free]
    rhs=[h[i]-sum((g[i][j]*c[j] for j in active),F(0)) for i in free]
    solution=solve(a,rhs)
    for i,v in zip(free,solution):c[i]=v
    gradient=[v-u for v,u in zip(mv(g,c),h)]
    valid=all(c[i]>=lower for i in (6,7)) and all(gradient[i]==0 for i in free) and all(gradient[i]>=0 for i in active)
    return c,gradient,valid

result={'schema':'hcsn-v3-saved-quadratic-floor-v74','status':'RUNNING','systems':[],'input_members':[],
        'archive_sha256':EXPECTED,'model_executions':0,'checkpoint_writes':0,
        'body_derivatives':0,'neural_optimizer_steps':0,'linear_system_solves_completed':0,
        'exact_ldl_decompositions_completed':0,
        'scope':'Exact stored-binary64 quadratic; not an error-bounded exact-row or free-rollout theorem'}
try:
    raw=ARCHIVE.read_bytes();assert len(raw)==1769490 and sha(raw)==EXPECTED
    archive=zipfile.ZipFile(io.BytesIO(raw))
    member_names=archive.namelist()
    input_rows=result['input_members']
    for candidate in range(4):
        records={}
        for name in ['COLLOCATION.json','REGRESSION.json']:
            suffix=f'inverse_output/round_0/candidate_{candidate}/{name}'
            matches=[x for x in member_names if x.endswith(suffix)]
            assert len(matches)==1
            b=archive.read(matches[0]);assert len(b)<=32768
            dest=HERE/'inputs'/f'candidate_{candidate}'/name;dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open('xb') as f:f.write(b)
            input_rows.append({'member':matches[0],'bytes':len(b),'sha256':sha(b)})
            records[name]=json.loads(b)
        q=records['COLLOCATION.json'];reg=records['REGRESSION.json']
        assert q['feasible'] and reg['success'] and q['scale']==[1,0.5,0.25,0.125][candidate]
        for cell in range(4):
            check();n=q['rows'][cell];assert n==20480
            g=[[frac(v) for v in row] for row in q['gram'][cell]]
            assert len(g)==8 and all(len(row)==8 for row in g)
            assert all(g[i][j]==g[j][i] for i in range(8) for j in range(8))
            h=[frac(v) for v in q['rhs'][cell]];assert len(h)==8
            ys=frac(q['y_square'][cell]);d=ldl(g)
            u=solve(g,h);assert mv(g,u)==h
            lower=F(1e-8);candidates=[]
            for mask in range(4):
                c,gradient,valid=optimum(g,h,lower,mask)
                candidates.append({'mask':mask,'valid':valid,'c':c,'gradient':gradient,
                                   'value':objective(g,h,ys,n,c)})
            valid=[x for x in candidates if x['valid']];assert valid
            best=min(valid,key=lambda x:x['value'])
            anchor=[frac(x) for x in reg['cells'][cell]['raw_anchor_effective_coefficients']]
            fitted=[frac(x) for x in reg['cells'][cell]['chosen']['effective_coefficients']]
            assert len(anchor)==len(fitted)==8
            assert all(fitted[i]>=lower and anchor[i]>=lower for i in (6,7))
            floor=best['value'];rv=objective(g,h,ys,n,fitted);av=objective(g,h,ys,n,anchor)
            assert floor<=rv and floor<=av
            result['systems'].append({'candidate':candidate,'scale':q['scale'],'cell':cell+4,'rows':n,
                'ldl_positive_diagonal':[pack(x) for x in d],
                'unconstrained_floor':pack(objective(g,h,ys,n,u)),
                'unconstrained_coefficients':[pack(x) for x in u],
                'constrained_floor':pack(floor),'anchor_value':pack(av),'ridge_value':pack(rv),
                'constrained_best_mask':best['mask'],'constrained_coefficients':[pack(x) for x in best['c']],
                'constrained_gradient_half_unnormalized':[pack(x) for x in best['gradient']],
                'active_sets':[{'mask':x['mask'],'kkt_valid':x['valid'],'value':pack(x['value'])} for x in candidates],
                'negative_saved_quadratic_floor':floor<0,
                'coefficients_applied_to_model':False})
    result['scale_aggregates']=[]
    def unpack(p):return F(int(p['numerator']),int(p['denominator']))
    for candidate in range(4):
        cells=[r for r in result['systems'] if r['candidate']==candidate]
        assert len(cells)==4
        av=sum((unpack(r['anchor_value']) for r in cells),F(0))/4
        rv=sum((unpack(r['ridge_value']) for r in cells),F(0))/4
        fv=sum((unpack(r['constrained_floor']) for r in cells),F(0))/4
        uv=sum((unpack(r['unconstrained_floor']) for r in cells),F(0))/4
        result['scale_aggregates'].append({'candidate':candidate,'scale':cells[0]['scale'],
            'anchor_mse':pack(av),'ridge_mse':pack(rv),'gain_constrained_floor_mse':pack(fv),
            'unconstrained_floor_mse':pack(uv),'anchor_to_ridge_reduction':pack(av-rv),
            'ridge_to_gain_constrained_floor_reduction':pack(rv-fv),
            'positive_gain_constraint_excess':pack(fv-uv),
            'remaining_fraction_of_anchor':pack(fv/av) if av>0 else None,
            'additional_fraction_of_anchor_reducible_without_ridge':pack((rv-fv)/av) if av>0 else None})
    result['input_members']=input_rows
    result['status']='COMPLETE_SAVED_QUADRATIC_DIAGNOSTIC'
except Exception as exc:
    result['status']='FAILED_PREFIX_RETAINED'
    result['failure']={'type':type(exc).__name__,'message':str(exc)}
finally:
    signal.alarm(0)
    result['wall_seconds']=time.monotonic()-START
    result['process_cpu_seconds']=time.process_time()-CPU
    result['source_sha256']=sha(Path(__file__).read_bytes())
    out=HERE/'RESULT.json'
    with out.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps({'status':result['status'],'systems':len(result['systems']),
                      'wall_seconds':result['wall_seconds'],'process_cpu_seconds':result['process_cpu_seconds'],
                      'failure':result.get('failure'),'result_sha256':sha(out.read_bytes())}))
