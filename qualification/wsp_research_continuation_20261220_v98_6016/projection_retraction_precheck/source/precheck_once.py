"""Read-only exact diagnostics of retained projection; no rounded candidate."""
import os,resource,signal,sys,time
CPU,WALL=time.process_time(),time.monotonic()
os.umask(0o077)
for name,lim in [('CPU',(30,31)),('AS',(512*1024**2,512*1024**2)),('FSIZE',(8*1024**2,8*1024**2)),('NOFILE',(64,64)),('CORE',(0,0))]:
    resource.setrlimit(getattr(resource,'RLIMIT_'+name),lim)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.getpriority(os.PRIO_PROCESS,0)<15:os.setpriority(os.PRIO_PROCESS,0,15)
def expired(*_):raise TimeoutError('fixed after-only exact diagnostic budget')
signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(45)
import gzip,hashlib,io,json,stat,traceback
from pathlib import Path
from fractions import Fraction as F

SOURCE_ROOT=Path('/home/qian-qi/.local/share/hepta-research/wsp601614-fixed-b49-q147-projection-v98-v2')
OUT=Path('/home/qian-qi/.local/share/hepta-research/wsp601614-q147-retraction-precheck-v98-v1')
INPUTS={
 'protocol':dict(path=str(SOURCE_ROOT/'PROTOCOL.json'),bytes=15594,sha256='09b93e1c6bea7faf8c78deec299d2a2fc730af3396c87cdadbe71ec5a65ecf97'),
 'result':dict(path=str(SOURCE_ROOT/'actual_projection_v1/RESULT.json'),bytes=7769,sha256='c1768ece746874f2ccdc040474e5c953e674ec5bb28a0210c9d3568820698833'),
 'terminal':dict(path=str(SOURCE_ROOT/'actual_projection_v1/TERMINAL.json'),bytes=243,sha256='80633807608fd7e66ff9bfc6a507cb51d069f3a5e279fc8ee6f263b0e22017bc'),
 'constraints':dict(path=str(SOURCE_ROOT/'actual_projection_v1/EXACT_HALF_MARGIN_CONSTRAINTS.private.json.gz'),bytes=984906,sha256='ef9f02f8f73343c7097dfc90e3bf8882a9a33481f7541a6da30b0fece1f443c8'),
 'check':dict(path=str(SOURCE_ROOT/'actual_projection_v1/EXACT_PRIMAL_DUAL_CERTIFICATE.private.json.gz'),bytes=142157,sha256='66e17d79f99534720adfd2b2a2c770108ed1c216076a05601c1c78ef4b35084f'),
 'x':dict(path=str(SOURCE_ROOT/'actual_projection_v1/CANDIDATE_Q147.f64le'),bytes=1176,sha256='cdcbe0dc2c0bba9e617498e11669938aa7f667f08963f6d1ec65eb91603b3fe9'),
 'x_body':dict(path=str(SOURCE_ROOT/'actual_projection_v1/CANDIDATE_BODY196.f64le'),bytes=1568,sha256='d9dc47ae308a3b804d1e78ffa819f30415c461c716ba98450f78f2eb62875418'),
 'dual':dict(path=str(SOURCE_ROOT/'actual_projection_v1/NONNEGATIVE_DUAL.f64le'),bytes=33064,sha256='4b217ceee2b928edf7507fa9525bc4698fec367310e29d72801b7a77354687b0'),
 'parent_body':dict(path='/home/qian-qi/wsp0b80-b49-shared-head-feasibility-v1/real_once/prepare/PARENT_BODY196.f64le',bytes=1568,sha256='f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033'),
 'target':dict(path='/home/qian-qi/.local/share/hepta-research/wsp601614-q147-native-preflight-quality-v13-v1/inputs/guard_rn32_v92/CANDIDATE_Q147.f64le',bytes=1176,sha256='ef45ca96080de3d8016fb6a7c044d7929b1ee013d2173759d13ed2b92056631e'),
 'ray':dict(path='/home/qian-qi/.local/share/hepta-research/wsp601614-q147-fixed-b49-exact-ray-v97-v1/actual_exact_proposal_v1/CANDIDATE_Q147.f64le',bytes=1176,sha256='f7c64492f5371ece93e8fb5ecbb09a01c3b970be10ac5951dcc20882b2d2a81b'),
 'ray_source':dict(path=str(SOURCE_ROOT/'ray_exact.py'),bytes=10572,sha256='b926676bcf802161e73ebefeaae335c9c96fa8f10473d8d6f159cefb5ff5d1e6'),
 'python':dict(path='/usr/bin/python3.14',bytes=7477160,sha256='52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41')}
COUNTS=dict(input_bytes=0,rows=0,coefficient_terms=0,output_bytes=0,solver_calls=0,Actor_calls=0,
            PMF_calls=0,model_gradient_steps=0,new_serialized_checkpoint_candidates=0,
            native_HIA_calls=0,new_worlds=0,production_writes=0)
READS,OUTPUTS={},{}
def need(ok,reason):
    if not ok:raise ValueError(reason)
def checkpoint():
    need(time.process_time()<25 and time.monotonic()-WALL<38,'exact work stops before finalization reserve')
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def token(st):return tuple(getattr(st,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode','st_nlink'))
def read_bound(entry):
    p=Path(entry['path']);before=p.lstat()
    need(p.is_absolute() and stat.S_ISREG(before.st_mode) and before.st_nlink==1
         and before.st_size==entry['bytes']<=8*1024**2,'fixed bounded single-link regular input')
    need(COUNTS['input_bytes']+before.st_size+1<=32*1024**2,'total fixed input read bound')
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC),'rb') as f:
        need(token(os.fstat(f.fileno()))==token(before),'opened fixed input object')
        raw=f.read(before.st_size+1);COUNTS['input_bytes']+=len(raw)
        need(token(os.fstat(f.fileno()))==token(before),'fixed input stable while read')
    need(token(p.lstat())==token(before) and pin(raw)=={k:entry[k] for k in ('bytes','sha256')},'complete original bytes')
    item=dict(pin(raw),token=list(token(before)))
    need(str(p) not in READS or READS[str(p)]==item,'same fixed input throughout')
    READS[str(p)]=item;checkpoint();return raw
def encoded(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def save(name,value):
    need(Path(name).name==name and len(OUTPUTS)<6,'bounded flat output namespace')
    raw=value if type(value) is bytes else encoded(value)
    need(len(raw)<=8*1024**2 and COUNTS['output_bytes']+len(raw)<=16*1024**2,'output byte limits')
    with os.fdopen(os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    need((OUT/name).read_bytes()==raw,'complete output readback');COUNTS['output_bytes']+=len(raw)
    OUTPUTS[name]=pin(raw);return dict(file=name,**pin(raw))
def gzip_json(raw,expected):
    with gzip.GzipFile(fileobj=io.BytesIO(raw),mode='rb') as f:
        b=f.read(16*1024**2+1);need(len(b)<=16*1024**2 and not f.read(1),'bounded complete logical gzip')
    need(pin(b)==expected,'fixed original logical payload');return json.loads(b)
def fraction(text):
    need(type(text) is str and len(text)<=2048,'bounded exact numeric text');x=F(text)
    need(max(x.numerator.bit_length(),x.denominator.bit_length())<=4096,'bounded rational bits');return x
def dot(coefficients,vector):return sum((a*vector[j] for j,a in coefficients),F(0))
def numbers(x):return dict(exact=str(x),approx=float(x))
def extract_q(body):
    need(len(body)==1568,'fixed 196 word body')
    return b''.join(body[row*384:(row+1)*384]+body[(192+row)*8:(193+row)*8] for row in range(3))

def main():
    need(sys.dont_write_bytecode and sys.pycache_prefix==str(OUT/'UNUSED_PYCACHE')
         and not (OUT/'UNUSED_PYCACHE').exists(),'fixed absent cache prefix')
    raw={name:read_bound(entry) for name,entry in INPUTS.items()}
    cfg=json.loads(raw['protocol']);previous=json.loads(raw['result']);terminal=json.loads(raw['terminal'])
    need(terminal['completed'] and terminal['result']['sha256']==INPUTS['result']['sha256']
         and previous['analysis_complete'] and not previous['eligible_for_separately_reviewed_original_producer_check'],
         'retained exact-rejected original candidate')
    need(previous['counts']['solver_calls']==1 and previous['counts']['checkpoint_candidates']==1,'sole original solve')
    for name in ('parent_body','target','ray'):
        key={'parent_body':'parent_body','target':'q147','ray':'retained_ray_q147'}[name]
        need(INPUTS[name]==cfg['inputs'][key],'same original input binding')
    sys.path.insert(0,str(SOURCE_ROOT));import ray_exact as ieee
    need(Path(ieee.__file__).resolve()==SOURCE_ROOT/'ray_exact.py','same finite word decoder')
    parent_raw=extract_q(raw['parent_body']);need(pin(parent_raw)==cfg['parent_q147'],'original parent words')
    need(extract_q(raw['x_body'])==raw['x'],'saved complete head and x agree')
    p=ieee.words64(parent_raw,147);x=ieee.words64(raw['x'],147)
    q=ieee.words64(raw['target'],147);ray=ieee.words64(raw['ray'],147);dual=ieee.words64(raw['dual'],4133)
    need(all(lam>=0 for lam in dual),'original nonnegative dual')
    records=gzip_json(raw['constraints'],previous['exact_constraint_artifact']['logical'])
    old=gzip_json(raw['check'],previous['certificate']['logical'])
    need(len(records)==4133 and len(old['half_margin_slacks'])==len(old['original_action_gaps'])==4133,'all original rows')
    u=F(1,1<<53);h=F(1,1<<1075);e=tuple(u*max(abs(a),abs(b))+h for a,b in zip(p,x))
    dx=tuple(a-b for a,b in zip(x,p));dq=tuple(a-b for a,b in zip(q,p))
    v=[F(0)]*147;dual_linear=F(0);complementarity=F(0)
    rows=[];failure=[];first_legal=[];anchor_failure=[];nonconstant=[];tlimits=[]
    for i,(record,lam) in enumerate(zip(records,dual)):
        checkpoint();need(record['ordinal']==i,'complete original ordinal sequence')
        pairs=record['coefficients'];need(len(pairs)<=147,'fixed row width');coeff=[];seen=set()
        for j,text in pairs:
            need(type(j) is int and 0<=j<147 and j not in seen,'unique original coefficient')
            a=fraction(text);need(a!=0,'sparse nonzero coefficient');seen.add(j);coeff.append((j,a))
        alpha=fraction(record['alpha']);beta=fraction(record['beta']);b=fraction(record['b'])
        half_rhs=fraction(record['half_rhs']);translated=fraction(record['translated_rhs'])
        need(alpha>=0 and half_rhs==b+alpha/2 and translated==-alpha/2,'same half-margin problem')
        need(dot(coeff,p)-b==alpha and dot(coeff,dq)==beta,'independent parent gap and target direction')
        sp=alpha/2;sx=dot(coeff,dx)-translated;gap=sx+sp
        need(sx==fraction(old['half_margin_slacks'][i]) and gap==fraction(old['original_action_gaps'][i]),'saved slacks reproduced')
        E=sum((abs(a)*e[j] for j,a in coeff),F(0))
        n1=sum((abs(a) for _,a in coeff),F(0));n2=sum((a*a for _,a in coeff),F(0));ni=max((abs(a) for _,a in coeff),default=F(0))
        clearance=sp-E
        if sx<0:failure.append(i)
        if gap<0 or (record['strict'] and gap<=0):first_legal.append(i)
        if coeff:
            nonconstant.append(i)
            if clearance<=0:anchor_failure.append(i)
            elif sx<E:
                ti=clearance/(sp-sx);need(0<ti<1,'sufficient line parameter interval');tlimits.append((ti,i))
        else:need(sp>=0 and E==0 and sx==sp,'constant original row remains feasible')
        if lam:
            for j,a in coeff:v[j]+=lam*a
            dual_linear+=lam*(translated-beta);complementarity+=lam*sx
        rows.append(dict(ordinal=i,source=record['source'],desired=record['desired'],other=record['other'],strict=record['strict'],
            nonzero_coefficients=len(coeff),alpha=str(alpha),parent_half_slack=str(sp),stored_x_slack=str(sx),
            stored_x_original_action_gap=str(gap),coefficient_l1=str(n1),coefficient_l2_squared=str(n2),coefficient_linf=str(ni),
            global_RN64_row_error_bound=str(E),parent_anchor_clearance=str(clearance),slack_over_l1=str(sx/n1) if n1 else None,
            dual_multiplier=str(lam),dual_complementarity_term=str(lam*sx)))
        COUNTS['rows']+=1;COUNTS['coefficient_terms']+=len(coeff)
    need(failure==old['violated_half_margin_ordinals'] and first_legal==old['violated_original_first_legal_ordinals'],'same failure sets')
    J=sum(((a-b)**2 for a,b in zip(x,q)),F(0))/2;Jp=sum(((a-b)**2 for a,b in zip(p,q)),F(0))/2
    Jr=sum(((a-b)**2 for a,b in zip(ray,q)),F(0))/2;dual_quad=sum((w*w for w in v),F(0))/2;g=dual_linear-dual_quad
    st=sum(((a-b-w)**2 for a,b,w in zip(x,q,v)),F(0));need(J-g==st/2+complementarity,'independent exact gap identity')
    for key,value in [('primal_objective',J),('dual_objective',g),('stationarity_squared',st),('complementarity_sum',complementarity),('raw_primal_dual_gap',J-g)]:
        need(value==fraction(old[key]),'same original exact quantity: '+key)
    need(Jp==fraction(previous['exact_gates']['parent_objective']) and Jr==fraction(previous['exact_gates']['retained_ray_objective']),'same comparison objectives')
    joint=ieee.squared_distance(raw['parent_body'],raw['x_body']);need(joint==fraction(previous['exact_gates']['stored_joint_norm2']),'same full196 radius term')
    minimum=min(tlimits,default=(F(1),None)) if not anchor_failure else None
    forecast=None
    if minimum is not None:
        K=64;t=F((minimum[0].numerator*(1<<K))//minimum[0].denominator,1<<K);epsilon=1-t
        need(0<=t<=minimum[0]<=1,'one fixed dyadic floor; no new checkpoint serialization')
        inner=sum(((a-b)*(c-a) for a,b,c in zip(x,q,p)),F(0));D2=sum((a*a for a in dx),F(0))
        ideal_J=J+epsilon*inner+epsilon*epsilon*D2/2
        # Scalar bounds only: no round_binary, no new Q vector/file/model.
        round_linear=sum((abs((a-b)+epsilon*(c-a))*err for a,b,c,err in zip(x,q,p,e)),F(0))
        round_quad=sum((err*err for err in e),F(0))/2
        upper=ideal_J+round_linear+round_quad
        lower=sum((max(F(0),abs((a-b)+epsilon*(c-a))-err)**2 for a,b,c,err in zip(x,q,p,e)),F(0))/2
        need(0<=lower<=ideal_J<=upper,'exact coordinate-box objective bounds')
        threshold=fraction(previous['exact_gates']['exact_gap_threshold']);dual_lower=max(F(0),g)
        radius_upper=joint-D2+t*t*D2+2*t*sum((abs(a)*err for a,err in zip(dx,e)),F(0))+2*round_quad
        forecast=dict(fixed_K=K,t_dyadic=numbers(t),epsilon=numbers(epsilon),cross_term=numbers(inner),
            parent_displacement_norm2=numbers(D2),ideal_line_objective=numbers(ideal_J),RN64_linear_bound=numbers(round_linear),
            RN64_quadratic_bound=numbers(round_quad),stored_objective_lower_bound=numbers(lower),stored_objective_upper_bound=numbers(upper),
            original_gap_lower_bound=numbers(lower-dual_lower),original_gap_upper_bound=numbers(upper-dual_lower),
            original_gap_threshold=numbers(threshold),upper_bound_guarantees_original_gap=upper-dual_lower<=threshold,
            lower_bound_proves_original_gap_failure=lower-dual_lower>threshold,
            upper_bound_guarantees_strict_parent_and_ray_improvement=upper<min(Jp,Jr),
            original_joint_norm2_upper_bound=numbers(radius_upper),
            upper_bound_guarantees_both_original_radii=all(radius_upper<=fraction(r) for r in cfg['original_squared_radii']),
            new_serialized_candidate_created=False,new_candidate_actual_objective_or_gap_computed=False)
    for name,entry in INPUTS.items():need(read_bound(entry)==raw[name],'all original bytes unchanged')
    worst=min(failure,key=lambda i:fraction(rows[i]['stored_x_slack'])) if failure else None
    normalized=min(nonconstant,key=lambda i:fraction(rows[i]['slack_over_l1'])) if nonconstant else None
    min_anchor=min(nonconstant,key=lambda i:fraction(rows[i]['parent_anchor_clearance'])) if nonconstant else None
    rows_raw=encoded(rows);need(len(rows_raw)<=32*1024**2,'bounded logical diagnostic rows')
    artifact=save('ROWS_DIAGNOSTIC.private.json.gz',gzip.compress(rows_raw,mtime=0));checkpoint()
    return dict(completed=True,schema='retained-projection-exact-retraction-precheck-v98-v1',original_result=pin(raw['result']),
        retained_x_unmodified=True,all_original_slacks_and_dual_terms_reproduced=True,all_original_source_input_bytes_unchanged=True,
        all_decisions_exact_rationals=True,total_rows=len(rows),nonconstant_rows=len(nonconstant),constant_rows=len(rows)-len(nonconstant),
        zero_alpha_rows=sum(fraction(row['alpha'])==0 for row in rows),positive_alpha_rows=sum(fraction(row['alpha'])>0 for row in rows),
        violated_half_margin_count=len(failure),violated_first_legal_count=len(first_legal),violated_alpha_zero=sum(fraction(rows[i]['alpha'])==0 for i in failure),
        failed_rows=[rows[i] for i in failure],worst_signed_slack_row=rows[worst] if worst is not None else None,
        worst_l1_normalized_slack_row=rows[normalized] if normalized is not None else None,
        minimum_parent_anchor_clearance_row=rows[min_anchor] if min_anchor is not None else None,
        all_nonconstant_parent_slacks_exceed_global_RN64_bounds=not anchor_failure,failed_anchor_ordinals=anchor_failure,
        t_star_exact=str(minimum[0]) if minimum else None,t_star_approx=float(minimum[0]) if minimum else None,
        limiting_row=rows[minimum[1]] if minimum and minimum[1] is not None else None,
        one_fixed_retraction_objective_forecast=forecast,no_parameter_sweep=True,
        primal_objective=numbers(J),parent_objective=numbers(Jp),retained_ray_objective=numbers(Jr),
        dual_linear_term=numbers(dual_linear),dual_quadratic_term=numbers(dual_quad),dual_objective=numbers(g),
        raw_infeasible_primal_dual_gap=numbers(J-g),stationarity_squared=numbers(st),complementarity_sum=numbers(complementarity),
        original_joint_norm2=numbers(joint),new_candidate_feasibility_or_quality_claim=False,
        rows_artifact=dict(stored=artifact,logical=pin(rows_raw)))

OUT.mkdir(mode=0o700)
try:result=main()
except BaseException as exc:
    result=dict(completed=False,schema='retained-projection-exact-retraction-precheck-v98-v1',
                error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
result.update(counts=dict(COUNTS),CPU_seconds=time.process_time()-CPU,whole_process_CPU_seconds=time.process_time(),wall_seconds=time.monotonic()-WALL)
within=lambda:time.process_time()<30 and time.monotonic()-WALL<45
result['completed']=bool(result['completed'] and within());save('INPUT_READS.json',READS);receipt=save('RESULT.json',result)
terminal=dict(completed=result['completed'] and within(),result=receipt,whole_process_CPU_seconds=time.process_time(),
              wall_seconds=time.monotonic()-WALL,new_checkpoint_candidates=0,model_or_solver_calls=0)
save('TERMINAL.json',terminal);fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
if not within():
    terminal['completed']=False;save('LATE_COMPLETION_FAILURE.json',dict(completed=False,reason='finalization limit'))
signal.alarm(0);print(json.dumps(terminal,sort_keys=True),flush=True)
raise SystemExit(0 if terminal['completed'] else 2)
