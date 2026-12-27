"""One exact necessary-budget analysis from retained scalars; no solver/model/candidate."""
import hashlib,json,os,resource,signal,sys,time
from pathlib import Path
from fractions import Fraction as F
C={'F64_decodes':0,'saved_d_decodes':0,'d_parent_products':0,'d_box_products':0,
   'fixed_B_squares':0,'positive_gap_squares':0,'positive_gap_divisions':0,
   'new_g_products':0,'new_Aq_products':0,'model_feature_solver_candidate_calls':0}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def same(b,p):return pin(b)=={k:p[k] for k in ('bytes','sha256')}
def enc(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def budget():need(time.process_time()<=3.75 and time.monotonic()-START<12,'cooperative bound')
def read(p):
    fd=os.open(p['path'],os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st=os.fstat(fd);need(st.st_size==p['bytes'] and st.st_size<=131072,'input extent')
        with os.fdopen(fd,'rb',closefd=False) as f:b=f.read(st.st_size+1)
    finally:os.close(fd)
    need(same(b,p),'whole input pin');return b
def write(name,b):
    need('/' not in name and len(b)<=131072,'output extent')
    fd=os.open(OUT/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        at=0
        while at<len(b):
            n=os.write(fd,b[at:]);need(n>0,'write progress');at+=n
        os.fsync(fd)
    finally:os.close(fd)
    need((OUT/name).read_bytes()==b,'output readback');return dict(name=name,**pin(b))
def saved(x):
    need(set(x)=={'numerator_hex','denominator_hex'},'saved pair schema')
    n,d=int(x['numerator_hex'],16),int(x['denominator_hex'],16)
    need(d>0 and max(abs(n).bit_length(),d.bit_length())<=65536,'bounded pair');return F(n,d)
def word(b,i):
    u=int.from_bytes(b[8*i:8*i+8],'little');e=(u>>52)&2047;m=u&((1<<52)-1)
    need(e!=2047,'finite original F64');n=m if e==0 else (1<<52)+m
    if u>>63:n=-n
    s=-1074 if e==0 else e-1075;C['F64_decodes']+=1
    return F(n<<s) if s>=0 else F(n,1<<(-s))
def exact(x):return {'numerator_hex':hex(x.numerator),'denominator_hex':hex(x.denominator),'fraction':str(x)}
def run(spec):
    raw={k:read(v) for k,v in spec['inputs'].items()}
    need(set(raw)=={'binding','receipt','parameters','v92','g8'},'five input roles')
    b=json.loads(raw['binding']);r=json.loads(raw['receipt']);v=json.loads(raw['v92']);g=json.loads(raw['g8'])
    need(r['completed'] and r['error'] is None and b['all_99_original_records_byte_identical']
         and b['all_99_lambda_original_bytes_bound'] and b['inherited_A_transpose_lambda_exact_zero'],'same original witness')
    need(b['original_head_radius_squared_exact']=='16' and b['same_parameter_layout']==
         {'q0':[0,147],'lower':[147,294],'upper':[294,441],'B49':[441,490],'parent196':[490,686]},'original roles and square16')
    params=raw['parameters'];need(len(params)==5488 and same(params,b['parameters'])
         and same(params[3528:3920],b['same_fixed_B49']),'same actual parameter words')
    need(v['completed'] and v['same_full_five_saved_taps'] and v['original147_sum_nonzero']
         and len(v['nonzero_original147_coordinates'])==96
         and v['sidecar_editable_flat_slots']==[0,1,2,3,4,5,6,9],'same V92 direction')
    need(same(raw['g8'],b['actual_saved_g8_source']) and g['support_rows']==99
         and g['lambda_A_zero_inherited'] and g['strict_original_target_requires_g_dot_z_gt_residual']
         and g['norm_bound_is_strict'] and g['h']=='1'
         and not g['box_proves_original_system_infeasible'],'same actual strict old99 bound')
    d=[saved(x) for x in v['original147_sum_exact']];C['saved_d_decodes']=len(d);need(len(d)==147,'all d')
    D=saved(v['original147_sum_L2_squared_exact']);need(D>0,'positive saved norm')
    beta=saved(v['required_rhs_sum_exact'])+saved(v['saved_Qdot_sum_exact'])
    need(beta==F(1,1048576),'unguarded original beta')
    oldgap=F(g['fixed_Q_residual_exact']);Lz=F(g['necessary_squared_norm_lower_bound'])
    need(oldgap>0 and Lz>0,'positive saved gap and strict cost')
    p=[word(params,490+j) for j in range(147)]
    lo=[word(params,147+j) for j in range(147)];hi=[word(params,294+j) for j in range(147)]
    need(all(a<=z for a,z in zip(lo,hi)),'original directed box')
    B=F(0)
    for j in range(49):
        a=word(params,441+j)-word(params,637+j);B+=a*a;C['fixed_B_squares']+=1;budget()
    dp=F(0);M=F(0)
    for j,a in enumerate(d):
        dp+=a*p[j];C['d_parent_products']+=1
        M+=a*(hi[j] if a>=0 else lo[j]);C['d_box_products']+=1;budget()
    gap=beta-dp;Lq=F(0)
    if gap>0:
        Lq=gap*gap/D;C['positive_gap_squares']=1;C['positive_gap_divisions']=1
    L=B+Lq+Lz
    need(C['F64_decodes']==539 and C['d_parent_products']==C['d_box_products']==147
         and C['fixed_B_squares']==49,'fixed operation counts')
    ans={'schema':'hepta.joint-q147-eight-slot.necessary-center-budget.v93',
         'original_comparisons':18251,'original_directed_box_rows':294,'original_total_square_budget':'16','sidecar_h':'1',
         'input_pins':{k:pin(x) for k,x in raw.items()},
         'fixed_B49_cost_squared':exact(B),'two_row_original_beta':exact(beta),
         'd_dot_pQ':exact(dp),'two_row_gap_at_P196_Q_center':exact(gap),'saved_d_norm_squared':exact(D),
         'Q_block_square_lower_bound':exact(Lq),'saved_z_block_strict_square_lower_bound':exact(Lz),
         'joint_square_lower_bound':exact(L),'budget_minus_necessary_lower_bound':exact(F(16)-L),
         'directed_Q_box_support_maximum':exact(M),'directed_Q_box_excluded':M<beta,
         'joint_sphere_necessary_condition_passes':L<F(16),'joint_sphere_excluded':L>=F(16),
         'joint_domain_excluded_by_either_bound':L>=F(16) or M<beta,
         'strict_old99_makes_combined_necessary_bound_strict':True,
         'Q_only_z_zero_original_contract_infeasible':True,'fixed_Q_R3_eight_slot_original_contract_infeasible':True,
         'joint_feasibility_inferred_from_passing':False,'F32_candidate_or_actual_actor_or_quality_verified':False,
         'new_g_computation':False,'new_Q_projection_or_candidate':False,
         'storage_scope':'Only new Q147 and eight slots F32. Retained body/B49 keep original types. No conversion here.',
         'scope':'Necessary bounds for original-center square16 with zero-parent sidecar extension. Passing is not a feasible point.'}
    out=write('NECESSARY_BUDGET_RESULT.json',enc(ans));budget();return out
START=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(4,5));resource.setrlimit(resource.RLIMIT_AS,(256*1048576,256*1048576))
resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576));signal.alarm(15)
source=Path(__file__).read_bytes();specraw=Path(sys.argv[1]).read_bytes();spec=json.loads(specraw)
need(spec['schema']=='hepta.joint-q8-center-budget-spec.v93' and same(source,spec['source']),'frozen self/spec')
OUT=Path(spec['output_root']);OUT.mkdir(mode=0o700)
write('INTENT.json',enc({'source':spec['source'],'spec':pin(specraw),'one_saved_scalar_calculation':True}))
ok=False;output=None;error=None
try:output=run(spec);ok=True
except BaseException as e:error={'type':type(e).__name__,'message':str(e)}
terminal={'completed':ok,'error':error,'source':spec['source'],'spec':pin(specraw),'counts':C,'output':output,
          'cpu_seconds_before_terminal':time.process_time(),'wall_seconds_before_terminal':time.monotonic()-START,
          'cooperative_check_after_result_readback':True,'final_small_terminal_IO_hard_limits_only':True}
t=write('TERMINAL.json',enc(terminal));print(json.dumps({'completed':ok,'terminal':t,'error':error}),flush=True)
sys.exit(0 if ok else 2)
