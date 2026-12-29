"""Source-bound real response feasibility; numerical LPs propose, exact algebra decides."""
from fractions import Fraction as F
from pathlib import Path, PurePosixPath
from itertools import combinations
import argparse, hashlib, io, json, math, os, resource, signal, sys, time, traceback, zipfile

COUNTS={'LP_dispatches':0,'LP_returns':0,'point_checks':0,'dual_support_solves':0,'head':0,'decoder':0,'encoder':0,'backward':0,'parameter_writes':0}
SOLVER_RETURNS=[]

def need(ok,message):
    if not ok:raise ValueError(message)

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def read(path,expected):
    p=Path(path);need(p.is_file() and not p.is_symlink(),'regular frozen input')
    raw=p.read_bytes();need(pin(raw)==expected,'identity:'+str(path));return raw

def fq(value):return F(int(value['numerator']),int(value['denominator']))

def serial(value):
    if type(value) is F:return {'numerator':str(value.numerator),'denominator':str(value.denominator)}
    if isinstance(value,dict):return {k:serial(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [serial(v) for v in value]
    return value

def write(root,name,value):
    raw=(json.dumps(serial(value),indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    need(len(raw)<=16*2**20,'bounded output')
    with (root/name).open('xb') as stream:stream.write(raw)
    return pin(raw)

def dot(x,y):return sum((a*b for a,b in zip(x,y)),F())

def power2_upper(value):
    need(value>0,'positive scale');answer=F(1)
    while answer<value:answer*=2
    return answer

def affine_solve(coefficients,rhs,initial):
    """Exact RREF; nonpivot variables keep a predeclared initial value."""
    n=len(initial);m=[list(a)+[F(b)] for a,b in zip(coefficients,rhs)];pivots=[];r=0
    for j in range(n):
        pivot=next((i for i in range(r,len(m)) if m[i][j]),None)
        if pivot is None:continue
        m[r],m[pivot]=m[pivot],m[r];q=m[r][j];m[r]=[v/q for v in m[r]]
        for i in range(len(m)):
            if i!=r and m[i][j]:
                q=m[i][j];m[i]=[a-q*b for a,b in zip(m[i],m[r])]
        pivots.append(j);r+=1
        if r==len(m):break
    if any(not any(row[:n]) and row[n] for row in m):return None,len(pivots)
    answer=list(initial);free=[j for j in range(n) if j not in pivots]
    for i,j in enumerate(pivots):answer[j]=m[i][n]-sum((m[i][k]*answer[k] for k in free),F())
    need(all(dot(a,answer)==b for a,b in zip(coefficients,rhs)),'exact solve residual')
    return answer,len(pivots)

def matrix_rank(rows,n):return affine_solve(rows,[F()]*len(rows),[F()]*n)[1]

def exact_point(z,rows):
    COUNTS['point_checks']+=1
    residuals=[dot(row['A'],z)-row['b'] for row in rows]
    passed=all(r>0 if row['strict'] else r>=0 for r,row in zip(residuals,rows))
    margin=min((r/row['s'] for r,row in zip(residuals,rows) if row['strict']),default=F())
    return dict(z=z,passed=passed,residuals=residuals,minimum_strict_margin_scaled=margin,
                all_original_weak_and_strict_constraints_checked=True)

def point_proposals(lp,rows,phase):
    if lp.x is None or len(lp.x)!=5 or not all(math.isfinite(float(v)) for v in lp.x):return []
    initial=[F.from_float(float(v)) for v in lp.x]
    output=[dict(method='F64_point_as_exact_rational',check=exact_point(initial[:4],rows))]
    equations=[row['A']+[F(1) if phase==1 else -row['s']] for row in rows]
    rhs=[row['b'] for row in rows]
    equations.append([F()]*4+[F(1) if phase==1 else F(-1)])
    rhs.append(F() if phase==1 else F(-1))
    ordering=sorted(range(len(equations)),key=lambda j:(abs(dot(equations[j],initial)-rhs[j]),j))[:16]
    chosen=[];rank=0
    for j in ordering:
        new_rank=matrix_rank([equations[k] for k in chosen+[j]],5)
        if new_rank>rank:chosen.append(j);rank=new_rank
        if rank==5:break
    refined,rank=affine_solve([equations[j] for j in chosen],[rhs[j] for j in chosen],initial)
    if refined is not None:
        output.append(dict(method='single_predeclared_active_affine_reconstruction',selected_rows=chosen,rank=rank,
            check=exact_point(refined[:4],rows)))
    return output

def exact_dual(lp,rows,phase):
    """At most eight numerical support hints; every accepted equality is exact."""
    margins=getattr(getattr(lp,'ineqlin',None),'marginals',None)
    extended=rows if phase==1 else rows+[dict(A=[F()]*4,b=F(-1),s=F(1),strict=False,kind='delta_cap')]
    if margins is None or len(margins)!=len(extended):return dict(status='no_dual_hints',certificates=[])
    pool=sorted([j for j,m in enumerate(margins) if math.isfinite(float(m)) and float(m)<0],
        key=lambda j:(float(margins[j]),j))[:8]
    best=None;attempts=0
    for size in range(1,min(5,len(pool))+1):
        for support in combinations(pool,size):
            columns=[extended[j]['A']+[F(1) if phase==1 else extended[j]['s']] for j in support]
            matrix=[[column[i] for column in columns] for i in range(5)]
            y,rank=affine_solve(matrix,[F()]*4+[F(1)],[F()]*size)
            attempts+=1;COUNTS['dual_support_solves']+=1
            if y is None or any(v<0 for v in y):continue
            need(all(sum((extended[j]['A'][i]*v for j,v in zip(support,y)),F())==0 for i in range(4)),'free-coordinate dual equality')
            need(sum(((F(1) if phase==1 else extended[j]['s'])*v for j,v in zip(support,y)),F())==1,'dual normalization')
            value=sum((extended[j]['b']*v for j,v in zip(support,y)),F())
            if phase==2:value=-value
            candidate=dict(support=list(support),weights=y,value=value,rank=rank,
                exact_stationarity=True,exact_nonnegativity=True,phase=phase)
            if best is None or (value>best['value'] if phase==1 else value<best['value']):best=candidate
    proved=best is not None and (best['value']>0 if phase==1 else best['value']<=0)
    return dict(status='exact_certificate_found' if best is not None else 'no_exact_certificate',
        hint_pool=pool,attempts=attempts,best=best,proves_infeasible=proved,
        meaning='Farkas weak infeasibility' if phase==1 else 'no positive strict margin')

def raw_solver(lp):
    def values(x):
        if x is None:return None
        return [float(v) if math.isfinite(float(v)) else repr(float(v)) for v in x]
    return dict(status=int(lp.status),success=bool(lp.success),message=str(lp.message),iterations=None if lp.nit is None else int(lp.nit),
        objective=None if lp.fun is None else (float(lp.fun) if math.isfinite(float(lp.fun)) else repr(float(lp.fun))),
        x=values(lp.x),inequality_residual=values(getattr(getattr(lp,'ineqlin',None),'residual',None)),
        inequality_marginals=values(getattr(getattr(lp,'ineqlin',None),'marginals',None)),
        numerical_result_is_not_a_certificate=True)

def solve_system(name,rows,np,linprog):
    outcome=dict(name=name,phases=[],status='unresolved',real_parameter_budget='unbounded; not a deployed model')
    for phase in (1,2):
        matrix=[[-float(x) for x in row['A']]+[-1.0 if phase==1 else float(row['s'])] for row in rows]
        rhs=[-float(row['b']) for row in rows]
        if phase==2:matrix.append([0.0]*4+[1.0]);rhs.append(1.0)
        objective=[0.0]*4+[1.0 if phase==1 else -1.0]
        COUNTS['LP_dispatches']+=1
        lp=linprog(objective,A_ub=np.asarray(matrix,dtype=np.float64),b_ub=np.asarray(rhs,dtype=np.float64),
            bounds=[(None,None)]*4+([(0,None)] if phase==1 else [(None,None)]),method='highs-ds',
            options={'presolve':True,'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9,'time_limit':5.0})
        COUNTS['LP_returns']+=1
        numerical_record=raw_solver(lp)
        SOLVER_RETURNS.append(dict(system=name,phase=phase,solver=numerical_record))
        points=point_proposals(lp,rows,phase);dual=exact_dual(lp,rows,phase)
        passed=[p for p in points if p['check']['passed']]
        need(not(passed and dual.get('proves_infeasible',False)),'contradictory exact primal and dual')
        outcome['phases'].append(dict(phase=phase,solver=numerical_record,point_proposals=points,dual=dual))
        if passed:
            outcome.update(status='proved_real_feasible',selected_witness=passed[0],certificate_phase=phase);break
        if dual.get('proves_infeasible',False):
            outcome.update(status='proved_mixed_strict_infeasible',selected_certificate=dual['best'],certificate_phase=phase);break
    return outcome

def normalize_row(A,b,strict,kind,index):
    scale=power2_upper(max(F(1),sum(map(abs,A),F()),abs(b)))
    return dict(A=[x/scale for x in A],b=b/scale,s=F(int(strict))/scale,strict=strict,
        positive_row_scale=scale,kind=kind,source_index=index)

def evaluate(protocol,here,output,result):
    sys.path.insert(0,str(here/'reference'))
    import bound,geometry_reference as geometry
    archive=read(protocol['paths']['NOOP_archive'],protocol['NOOP_archive'])
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        manifest=json.loads(z.read('SOURCE_MANIFEST.json'));files={}
        need(set(z.namelist())==set(manifest['files'])|{'SOURCE_MANIFEST.json'},'archive member axis')
        for n,identity in manifest['files'].items():
            b=z.read(n);need(pin(b)==identity,'NOOP member');files[n]=b
    noop_raw=files['results/RESULT.json'];need(pin(noop_raw)==protocol['NOOP_result'],'NOOP pin')
    noop=json.loads(noop_raw);need(noop['status']=='passed' and noop['all_72_noop_word_equal'],'qualified source')
    cert=json.loads(read(protocol['paths']['geometry_certificate'],protocol['geometry_certificate']))
    need(cert['ranks']['PRICE32']['rank']==32 and cert['ranks']['ALL72']['rank']==36,'frozen response dimensions')
    arrays={n:files['results/'+n] for n in noop['artifacts']}
    for n,identity in noop['artifacts'].items():need(pin(arrays[n])==identity,'array identity')
    hbytes=arrays['ACT256.private.f32le'];sbytes=arrays['BASE_LOGITS.private.f32le']
    h=[bound.f32_words(hbytes[i*1024:i*1024+256]) for i in range(72)]
    base=[bound.f32_words(sbytes[i*8:i*8+8]) for i in range(72)]
    a=bound.f32_words(arrays['CHILD_A.private.f32le']);b=bound.f32_words(arrays['CHILD_B.private.f32le'])
    need(len(a)==64 and b[0]==-b[1] and b[0]!=0,'original fixed antisymmetric B')
    old_v=[(b[0]-b[1])*x for x in a];price_basis=cert['PRICE_primitive_basis']
    q=[];centers=[];targets=[]
    for i in range(32,72):
        coefficients=[fq(x) for x in cert['projections'][i]['coefficients']]
        projection=[sum((c*row[j] for c,row in zip(coefficients,price_basis)),F()) for j in range(64)]
        q.append([x-y for x,y in zip(h[i],projection)])
        center=base[i][0]-base[i][1]+dot(h[i],old_v)
        need(center==fq(cert['cases'][0]['rows'][i]['ideal_child_gap']),'exact ideal center matches frozen certificate')
        centers.append(center);targets.append(noop['v2_observations'][i]['target'])
    rank=geometry.exact_rank(q);need(rank['rank']==4,'exact four-dimensional response rank')
    COUNTS['exact_response_rank_eliminations']=1
    ids=rank['independent_rows'];basis=[q[i] for i in ids]
    need(all(dot(row,p)==0 for row in basis for p in h[:32]),'exact PRICE orthogonality')
    gram=[[dot(x,y) for y in basis] for x in basis];alpha=[]
    for row in q:
        coefficients,r=affine_solve(gram,[dot(row,x) for x in basis],[F()]*4)
        need(r==4 and coefficients is not None,'independent response Gram')
        need(all(row[j]==sum((c*x[j] for c,x in zip(coefficients,basis)),F()) for j in range(64)),'all response coordinates reconstructed exactly')
        alpha.append(coefficients)
    COUNTS['exact_response_Gram_RHS']=40
    need(targets.count(0)==targets.count(1)==20,'same exposed target balance')
    temperature=fq(cert['temperature']);theta_low=fq(cert['ideal_threshold_interval'][0]);theta_high=fq(cert['literal_threshold_interval'][1])
    need(0<theta_low<theta_high<10*temperature,'fixed ideal threshold bracket')
    scale=power2_upper(max(F(1),max(map(abs,centers)),theta_high,10*temperature))
    systems={}
    for name in ('raw','v2_inner','v2_outer'):
        rows=[]
        for j,(coeff,c,target) in enumerate(zip(alpha,centers,targets)):
            need(target in (0,1),'fixed target')
            if name=='raw':threshold=F()
            elif name=='v2_inner':threshold=theta_high if target==0 else theta_low
            else:threshold=theta_low if target==0 else theta_high
            sign=1 if target==0 else -1
            rows.append(normalize_row([sign*x for x in coeff],sign*(threshold-c)/scale,target==1,'classification',j+32))
            if name!='raw':
                rows.append(normalize_row(coeff,(-10*temperature-c)/scale,False,'coverage_lower',j+32))
                rows.append(normalize_row([-x for x in coeff],(c-10*temperature)/scale,False,'coverage_upper',j+32))
        systems[name]=rows
    matrix_record=dict(schema='hepta-act4-unbounded-exact-system-v1',original_NOOP=protocol['NOOP_archive'],original_geometry=protocol['geometry_certificate'],
        rank=rank,response_basis_ACT_indices=[i+32 for i in ids],response_basis=basis,gram=gram,response_coefficients=alpha,
        ideal_centers=centers,targets=targets,temperature=temperature,theta_bracket=[theta_low,theta_high],coordinate_scale=scale,
        systems=systems,orthogonality_and_reconstruction_exact=True,mathematical_realization='Delta_v=Q^T(QQ^T)^(-1)*(S*z)',
        original_radius_enforced=False,actual_PRICE_bytes_enforced=False,actual_decoder_error_contract=False)
    result['matrix']=write(output,'MATRIX.private.json',matrix_record)
    import numpy as np,scipy
    from scipy.optimize import linprog
    versions=[]
    try:
        from scipy.optimize._highspy import _core
        versions.append('.'.join(str(getattr(_core,'HIGHS_VERSION_'+x)) for x in ('MAJOR','MINOR','PATCH')))
    except (ImportError,AttributeError):pass
    need(not any(n=='torch' or n.startswith('torch.') for n in sys.modules),'no Torch import')
    result['environment']=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,highs_versions=versions,
        solver='highs-ds',installation_performed=False,versions_observed_not_selected=True)
    result['systems']={}
    for name,rows in systems.items():result['systems'][name]=solve_system(name,rows,np,linprog)
    inner=result['systems']['v2_inner']['status'];outer=result['systems']['v2_outer']['status']
    need(not(inner=='proved_real_feasible' and outer=='proved_mixed_strict_infeasible'),'inner/outer contradiction')
    result['v2_ideal_both_thresholds']=('proved_real_feasible' if inner=='proved_real_feasible' else
        'proved_mixed_strict_infeasible' if outer=='proved_mixed_strict_infeasible' else 'unresolved_bracket_or_numerical_proposal')
    result['raw_status']=result['systems']['raw']['status']
    need(COUNTS['LP_dispatches']<=6,'fixed LP dispatch budget')
    result['coordinate_scale']=scale;result['source_response_rank']=4
    result['scope']=dict(real_parameters_unbounded=True,old_budget_success=False,new_model=False,new_actor_calls=0,
        original_PRICE_byte_preservation=False,actual_softmax_contract_established=False,new_labels=False,
        infeasible_means_all_40_targets_not_simultaneously_realizable=True,any_partial_improvement_ruled_out=False)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--protocol',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();here=Path(__file__).resolve().parent
    os.umask(0o077);sys.dont_write_bytecode=True
    if hasattr(sys,'set_int_max_str_digits'):sys.set_int_max_str_digits(50000)
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
    os.environ.pop('SCIPY_ARRAY_API',None)
    protocol_raw=args.protocol.read_bytes();protocol=json.loads(protocol_raw)
    need(protocol['schema']=='hepta-act4-unbounded-protocol-v1','schema')
    for name,identity in protocol['source_files'].items():
        path=PurePosixPath(name);need(not path.is_absolute() and '..' not in path.parts,'source path');read(here/name,identity)
    args.output.mkdir(mode=0o700,exist_ok=False)
    available=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{available[0]})
    resource.setrlimit(resource.RLIMIT_CPU,(90,91));resource.setrlimit(resource.RLIMIT_AS,(4*2**30,4*2**30));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def expire(*_):raise TimeoutError('fixed unbounded-response feasibility budget')
    signal.signal(signal.SIGALRM,expire);signal.alarm(110)
    start,cpu=time.monotonic(),time.process_time()
    result=dict(schema='hepta-act4-unbounded-result-v1',status='running',protocol=pin(protocol_raw),source=protocol['source_files']['SOURCE.py'],
        scientific_runs=1,counts=COUNTS,solver_returns_before_exact_checks=SOLVER_RETURNS,no_model_quality_improvement_claim=True)
    exit_code=0
    try:evaluate(protocol,here,args.output,result);result['status']='completed_exact_certificate_attempt'
    except BaseException as error:
        exit_code=1;result.update(status='failed_preserved',error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
    result['resource']=dict(wall_seconds_before_result=time.monotonic()-start,CPU_seconds_before_result=time.process_time()-cpu,
        max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,affinity=sorted(os.sched_getaffinity(0)))
    identity=write(args.output,'RESULT.json',result);signal.alarm(0)
    print(json.dumps(dict(status=result['status'],raw_status=result.get('raw_status'),v2_status=result.get('v2_ideal_both_thresholds'),
        result=identity,wall_seconds_total=time.monotonic()-start,CPU_seconds_total=time.process_time()-cpu),sort_keys=True),flush=True)
    return exit_code

if __name__=='__main__':raise SystemExit(main())
