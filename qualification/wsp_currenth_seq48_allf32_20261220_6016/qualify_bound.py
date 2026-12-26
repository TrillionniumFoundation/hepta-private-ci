"""One exact bound check; no inference, optimization or native execution."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,os,resource,stat,struct,sys,time
ROOT=Path(__file__).resolve().parent
START_CPU,START_WALL=time.process_time(),time.monotonic()

def need(ok,label):
    if not ok:raise ValueError(label)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read_pin(pin):
    path=Path(pin['path']);need(path.is_absolute(),'absolute pin')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==pin['bytes'] and a.st_size<=4<<20,'source kind/size')
        with os.fdopen(fd,'rb',closefd=False) as stream:raw=stream.read((4<<20)+1)
        b=os.fstat(fd)
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns),'stable source')
    finally:os.close(fd)
    need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'source identity')
    return raw
def rat(x):
    need(set(x)=={'numerator','denominator'},'rational fields')
    n,d=int(x['numerator']),int(x['denominator']);need(d>0,'denominator')
    q=F(n,d);need((q.numerator,q.denominator)==(n,d),'reduced rational')
    return q
def enc(x):
    if isinstance(x,F):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,dict):return {k:enc(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [enc(v) for v in x]
    return x
def save(path,obj):
    raw=(json.dumps(enc(obj),sort_keys=True,indent=2)+'\n').encode()
    with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def f32(word):
    e,f=(word>>23)&255,word&((1<<23)-1);need(e!=255,'finite F32')
    if e==0:q=F(f,1<<149)
    else:
        m,k=(1<<23)+f,e-150
        q=F(m<<k) if k>=0 else F(m,1<<-k)
    return -q if word>>31 else q
def reference(raw):
    need(len(raw)==17592,'complete R')
    length=struct.unpack_from('<Q',raw)[0];need(0<length<=4096,'bounded header')
    header=json.loads(raw[8:8+length]);data=raw[8+length:]
    expected={'network.w1':([48,85],[0,16320]),'network.b1':([48],[16320,16512]),
              'network.w2':([4,48],[16512,17280]),'network.b2':([4],[17280,17296])}
    need(set(header)==set(expected) and len(data)==17296,'original complete layout')
    for name,(shape,offsets) in expected.items():
        need(header[name]=={'dtype':'F32','shape':shape,'data_offsets':offsets},'tensor '+name)
    w,b=struct.unpack_from('<192I',data,16512),struct.unpack_from('<4I',data,17280)
    words=[v for j in range(3) for v in (*w[48*j:48*(j+1)],b[j])]
    values=[f32(x) for x in words];need(len(values)==147,'Q147')
    m=max(abs(x) for x in values)
    owners=[{'q_action':i//49+1,'coordinate':i%49,'is_bias':i%49==48,
             'f32_le_hex':struct.pack('<I',words[i]).hex()} for i,x in enumerate(values) if abs(x)==m]
    return m,owners,sha(struct.pack('<147I',*words))

def main(protocol_path,protocol_sha):
    raw=Path(protocol_path).read_bytes();need(sha(raw)==protocol_sha,'frozen protocol')
    p=json.loads(raw)
    need(p['scientific_key']=='wsp601614-currenth-seq48-allf32-bound-20261220-v1','one key')
    need(Path(protocol_path)==ROOT/'PROTOCOL_FROZEN.json','protocol path')
    need(sys.flags.isolated==sys.flags.no_site==1,'isolated no-site')
    limits={name:list(resource.getrlimit(kind)) for name,kind in (
        ('CPU',resource.RLIMIT_CPU),('AS',resource.RLIMIT_AS),('FSIZE',resource.RLIMIT_FSIZE),
        ('NOFILE',resource.RLIMIT_NOFILE),('CORE',resource.RLIMIT_CORE))}
    need(limits=={'CPU':[5,6],'AS':[268435456,268435456],'FSIZE':[4194304,4194304],
                 'NOFILE':[64,64],'CORE':[0,0]},'frozen limits')
    need(os.sched_getaffinity(0)=={0} and os.getpriority(os.PRIO_PROCESS,0)>=15,'core/nice')
    out=Path(p['output_root']);need(out==ROOT.parent/'currenth_seq48_bound_execution_v1','output root')
    out.mkdir(mode=0o700)
    save(out/'INTENT.json',{'scientific_key':p['scientific_key'],'protocol_sha256':protocol_sha,
                          'actual_new_model_native_solver_calls':0,'automatic_retry':False})
    d={role:read_pin(pin) for role,pin in p['files'].items()}
    for pin in p['source_files']:read_pin(pin)
    oldp=json.loads(d['PREVIOUS_PROTOCOL'])
    for role,pin in oldp['files'].items():
        body=d['ORIGINAL_'+role]
        need(len(body)==pin['bytes'] and sha(body)==pin['sha256'],'previous full input '+role)
    old=json.loads(d['PREVIOUS_RESULT'])
    need(old['schema']=='hepta.currenth-fixed99-explicit-error-budget.v1' and old['exit_code']==0 and
         old['mathematical_replay_completed'] is True and old['same_original_positive_comparisons']==99 and
         old['current_supported_H_rows']==98 and old['actual_saved_terminal_rows']==50 and
         old['inputs_unchanged_after'] is True,'completed previous99')
    native=json.loads(d['NATIVE_PRIOR_STAGE1_RESULT'])
    need(native['passed'] is True and native['native_calls']==native['native_calls_returned']==141 and
         native['source_sha256']==sha(d['NATIVE_SOURCE']) and native['kernel_sha256']==sha(d['NATIVE_ELF']),
         'retained native qualification')
    need(sha(d['NATIVE_ELF'])=='a91b8a073120cb9f650c7bde48736e57bb7149586bd3ad3b68a88c9f4191c76d','original ELF')
    h=d['ORIGINAL_H'];need(len(h)==2288*48*8,'complete current H')
    max_h_word=0
    for (word,) in struct.iter_unpack('<Q',h):
        magnitude=word&((1<<63)-1)
        need(magnitude<=0x3ff0000000000000,'H native range')
        max_h_word=max(max_h_word,magnitude)
    scores=d['ORIGINAL_HEAD_Q'];need(len(scores)==50*6*8,'complete50 scores')
    for row in struct.iter_unpack('<6Q',scores):
        need(row[0]==0 and all((row[a]&((1<<63)-1))<=0x3ff0000000000000 for a in (4,5)),
             'copied STOP/terminal native input range')
    m,owners,words_sha=reference(d['ORIGINAL_R'])
    smax=49*(m+4);u,eta=F(1,1<<53),F(1,1<<1075)
    denominator=1-100*u;gamma=100*u/denominator
    relative,underflow=gamma*smax,100*eta/denominator;epsilon=relative+underflow
    M,WQ=rat(old['strict_gap_rational_lower']),rat(old['Q_error_weight'])
    t0,upper=rat(old['T0']),rat(old['ball_support_rational_upper'])
    rho2,n2=rat(old['remaining_Q_radius_squared']),rat(old['summed_normal_norm_squared'])
    need(M>0 and WQ>0 and M==t0-upper and rho2>0 and n2>=0 and upper>=0 and
         upper*upper>=rho2*n2,'prior exact relationships')
    need(gamma==F(100,(1<<53)-100) and smax<(1<<137),'explicit arithmetic bound')
    cost=WQ*epsilon;remaining,nu=M-cost,t0-cost
    margin_pass=remaining>0;square_pass=nu>0 and nu*nu>rho2*n2
    need(margin_pass==square_pass,'two exact predicates agree for fixed data')
    for role,pin in p['files'].items():need(read_pin(pin)==d[role],'input unchanged')
    for pin in p['source_files']:read_pin(pin)
    need(time.process_time()-START_CPU<4 and time.monotonic()-START_WALL<12,'internal deadline')
    answer={
      'schema':'hepta.currenth-seq48-allf32-bound-result.v1','scientific_key':p['scientific_key'],
      'mathematical_check_completed':True,'input_pins_unchanged':True,
      'reference_Q_max_absolute':m,'maximum_reference_owners':owners,'reference_Q147_words_sha256':words_sha,
      'all_H_words_checked':109824,'maximum_H_absolute_word_le_hex':struct.pack('<Q',max_h_word).hex(),
      'fixed_terminal_rows_checked_for_native_input':50,'S_max_all_candidates':smax,
      'unit_roundoff':u,'half_minimum_subnormal':eta,'gamma100':gamma,
      'relative_error_term':relative,'additive_underflow_error_term':underflow,
      'uniform_Q_absolute_error_bound_all_candidates':epsilon,'previous_strict_gap_lower':M,
      'Q_error_weight':WQ,'terminal_error_bound':F(0),'weighted_error_bound':cost,
      'remaining_strict_gap_lower':remaining,'exact_margin_predicate_passed':margin_pass,
      'exact_square_predicate_passed':square_pass,
      'saved_H_seq48_F32_R4_fixed_B_target_contract_excluded':margin_pass and square_pass,
      'arithmetic_operations_per_Q_contract':{'F32_exact_widen':49,'F64_multiply':48,'F64_add':49},
      'actual_new_model_H_head_Actor_sigmoid_DP_LP_native_compile_training_weight_lambda_calls':0,
      'current_BLAS_all_candidate_bound_claimed':False,'full_Actor_exclusion_claimed':False,
      'global_NDU_optimality_or_quality_claimed':False,'production_admission':False,
      'scope':'Pinned saved H, copied actual terminals, fixed BP4 Belief, original R4 ball, original99 comparisons, qualified HIA sequential48+bias arithmetic only.',
      'implementation_trust':'Reviewed SSE2 semantics and retained kernel qualification; no whole-compiler refinement proof.',
      'native_source_sha256':sha(d['NATIVE_SOURCE']),'retained_ELF_sha256':sha(d['NATIVE_ELF']),
      'previous_result_sha256':sha(d['PREVIOUS_RESULT']),'automatic_retry':False,
      'observed_limits':limits,'CPU_seconds':time.process_time()-START_CPU,
      'wall_seconds':time.monotonic()-START_WALL,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
      'exit_code':0}
    save(out/'RESULT.json',answer)
    print(json.dumps({'completed':True,'domain_excluded':margin_pass and square_pass,
                      'new_model_native_solver_calls':0,'output':str(out/'RESULT.json')}))

if __name__=='__main__':
    need(len(sys.argv)==3,'protocol path and SHA only')
    main(sys.argv[1],sys.argv[2])
