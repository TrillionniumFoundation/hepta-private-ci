"""R4 deterministic fine-grid input normalization; same R1 target and R2 diagonal congruence."""
import argparse, ctypes, hashlib, importlib.util, io, json, math, os, signal, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
N,R,Q=161,10,1<<28
ENTRY='ridge_q28_packed161'
PARAMS=['readbuf','readbuf','readbuf','mutbuf','mutbuf','mutbuf','usize','usize','usize']
def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(path,value):
    raw=value if isinstance(value,bytes) else (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
def pin(path):
    raw=Path(path).read_bytes();return {'path':str(Path(path).resolve()),'bytes':len(raw),'sha256':sha(raw)}
def checked(record):
    raw=Path(record['path']).read_bytes()
    if len(raw)!=record['bytes'] or sha(raw)!=record['sha256']:raise ValueError('frozen input identity differs')
    return raw
def module(name,record):
    checked(record);spec=importlib.util.spec_from_file_location(name,record['path'])
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result
def power_ceil(value):return 2.0**max(0,math.ceil(math.log2(max(1.0,float(value)))))
def read_protocol(expected):
    raw=(ROOT/'PROTOCOL.private.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('R4 protocol changed')
    p=json.loads(raw)
    for r in p['inputs'].values():checked(r)
    return p

def prepare(r1):
    old_native=pin(r1/'NATIVE_PROTOCOL.private.json');old=json.loads(checked(old_native))
    if old_native['sha256']!='4897288d32bdbfdf69755096e93b7bd611e194b5fe0a6817bebb5771b1276e1e':raise ValueError('R1 protocol identity differs')
    inputs=dict(old['inputs']);inputs.update(r4_driver=pin(__file__),r4_method=pin(ROOT/'METHOD_R4_ZH.md'),r1_native_protocol=old_native)
    selection=json.loads(checked(inputs['frozen_selection']));inputs['selected_fp64_candidate']=selection['families']['margin_projection']['candidate']
    fit=json.loads(checked(inputs['fit_protocol']));test=fit['old_test']
    p={'schema':'hepta.wsp.diagonal-congruence-native.r4','inputs':inputs,'compiler_root':old['compiler_root'],
       'native_root':old['native_root'],'selected_family':'margin_projection','selected_lambda':old['selected_lambda'],
       'frozen_selection_sha256':inputs['frozen_selection']['sha256'],'support':[N,R],
       'D_rule':'e_i=-floor(log2(A_ii)/2+1/2); D_i=2**e_i; only the positive TRAIN normal diagonal',
       'congruence':'A_prime=D A D; B_prime=D B; theta=D z; retain lambda*D^2 inside A_prime',
       'A_scale_rule':'ceil(2**12 * maxabs(A_prime)) / 2**12; one deterministic normalization, not a candidate search',
       'B_scale_rule':'smallest power of two >= max(1,Frobenius_norm(B_prime)); RHS only, no solution-based scaling',
       'quantization':'RNE signed Q28; exactly symmetric dense matrix checked before lower packing',
       'gates':{'Q':Q,'input_abs_max':Q,'pivot_min':1<<16,'intermediate_abs_max':8*Q,'tolerance':512},
       'views_bytes':[65536,38792,12880,65536,51672,12880],'loan_count':6,
       'reference_calls':1,'native_calls_on_reference_success':1,'native_calls_on_reference_refusal':0,
       'retry_count':0,'new_fit_calls':0,'gradient_calls':0,'new_parameter_selection':False,
       'alignment_gate':'maxabs(theta_native-theta_FP64) <= 1e-3*max(1,maxabs(theta_FP64))',
       'stationarity_gate':'||A theta_native-B||inf/(||A||inf*||theta_native||inf+||B||inf) <= 1e-6',
       'success_replay':{'native_copy_calls':10,'complete_tensors':13,'unchanged_tensors':11,'development_rows':1495,'historical_rows':3498,'feature_passes':2,'full_forwards':4},
       'historical_test':{'path':fit['test_file'],'bytes':test['bytes'],'sha256':test['sha256']},
       'historical_test_exposed':True,'post_test_selection':False,'source_checkpoint_writes':0,'production_changes':0,
       'stage_wall_seconds':300,'threads':1,'failure_policy':'Preserve refusal/owners. No changed gates or retry. No native dispatch after reference refusal.'}
    for r in inputs.values():checked(r)
    save(ROOT/'PROTOCOL.private.json',p)
    print(json.dumps({'status':'FROZEN_BEFORE_R4_NUMERICAL_EXECUTION','protocol_sha256':pin(ROOT/'PROTOCOL.private.json')['sha256']}))

def traced_reference(ref,aq,bq):
    lines=Path(ref.__file__).read_text().splitlines();pivot_lines={i+1 for i,s in enumerate(lines) if s.strip()=='if v < MIN_PIVOT:'}
    residual_lines={i+1 for i,s in enumerate(lines) if s.strip()=='if abs(residual) > tolerance:'}
    trace={'pivots':[],'residual_rows_checked':0,'maximum_integer_residual':0,'maximum_bounded_operand_abs':0}
    main,bounded=ref.fixed_ldlt.__code__,ref.bounded.__code__
    def observe(frame,event,arg):
        if frame.f_code is main:
            v=frame.f_locals
            if event=='line' and frame.f_lineno in pivot_lines:trace['pivots'].append({'index':int(v['j']),'Q28_value':int(v['v'])})
            if event=='line' and frame.f_lineno in residual_lines:
                trace['residual_rows_checked']+=1;trace['maximum_integer_residual']=max(trace['maximum_integer_residual'],abs(int(v['residual'])))
            if event=='return':trace['return_context']={k:int(v[k]) for k in ['j','i','c','v','residual'] if k in v and isinstance(v[k],int)}
            return observe
        if frame.f_code is bounded:
            if event=='call':
                value=int(frame.f_locals['x']);trace['maximum_bounded_operand_abs']=max(trace['maximum_bounded_operand_abs'],abs(value))
                if abs(value)>ref.LIMIT and 'first_range_violation' not in trace:trace['first_range_violation']=value
            return None
        return None
    previous=sys.gettrace();sys.settrace(observe)
    try:status,scratch,solution=ref.fixed_ldlt(aq.ravel().tolist(),bq.ravel().tolist(),N,R,512,ref.unpack_ints(b'\xd3'*((N*N+N*R)*8)))
    finally:sys.settrace(previous)
    trace.update(status=int(status),minimum_observed_pivot=min((v['Q28_value'] for v in trace['pivots']),default=None))
    return status,scratch,solution,trace

def reference(expected):
    import numpy as np
    p=read_protocol(expected);out=ROOT/'reference_r4';out.mkdir(exist_ok=False);start,cpu=time.monotonic(),time.process_time()
    result={'schema':'hepta.wsp.diagonal-congruence-reference.r4','status':'FAILED_OR_PARTIAL','reference_calls':0,'native_calls':0,'test_reads':0,'new_fits':0}
    try:
        with np.load(io.BytesIO(checked(p['inputs']['selected_normal_system'])),allow_pickle=False) as z:a,b=z['A'].copy(),z['B'].copy()
        diag=np.diag(a)
        if a.shape!=(N,N) or b.shape!=(N,R) or not np.array_equal(a,a.T) or not np.isfinite(a).all() or not np.isfinite(b).all() or not np.all(diag>0):raise ValueError('finite symmetric positive-diagonal TRAIN system required')
        exponent=-np.floor(np.log2(diag)/2.0+0.5).astype(np.int64);d=np.ldexp(np.ones(N),exponent)
        ap=d[:,None]*a*d[None,:];bp=d[:,None]*b
        if not np.array_equal(ap/d[:,None]/d[None,:],a) or not np.array_equal(bp/d[:,None],b):raise ValueError('power-of-two congruence failed exact round trip')
        if not np.array_equal(ap,ap.T):raise ValueError('transformed dense upper/lower differ')
        ascale=math.ceil((2**12)*float(np.max(np.abs(ap))))/(2**12);bscale=power_ceil(np.linalg.norm(bp))
        aq=np.rint((ap/ascale)*Q).astype('<i8');bq=np.rint((bp/bscale)*Q).astype('<i8')
        if np.max(np.abs(aq))>Q or np.max(np.abs(bq))>Q or not np.array_equal(aq,aq.T):raise ValueError('Q28 input domain differs')
        for name,v in [('D_exponents',exponent.astype('<i8')),('D',d.astype('<f8')),('A_prime',ap.astype('<f8')),('B_prime',bp.astype('<f8')),('A_quantized',aq),('B_quantized',bq)]:save(out/(name+'.private.bin'),v.tobytes())
        packed=Path(p['inputs']['packed_source']['path']).parent;sys.path.insert(0,str(packed))
        import dense_reference as ref
        import qualify_packed as qualify
        if Path(ref.__file__).resolve()!=(packed/'dense_reference.py').resolve():raise ValueError('reference import origin differs')
        joined=qualify.review_build();result['joined_build']=joined
        result['reference_calls']+=1;status,scratch,solution,trace=traced_reference(ref,aq,bq)
        save(out/'TRACE.private.json',trace)
        packed_a=ref.pack_ints(int(aq[i,j]) for i in range(N) for j in range(i+1));ss=(N*(N+1)//2+N*R)*8
        payload=[packed_a[:65536],packed_a[65536:],bq.tobytes(),b'\xd3'*65536,b'\xd3'*(ss-65536),b'\xe7'*(N*R*8)]
        packed_s=ref.pack_ints([scratch[i*N+j] for i in range(N) for j in range(i+1)]+scratch[N*N:]);wanted=list(payload)
        if status in [1,5,6,7]:wanted[3],wanted[4]=packed_s[:65536],packed_s[65536:]
        if status==1:wanted[5]=ref.pack_solution(solution)
        before=[];after=[];prefix=(0xa1,0xb2,0xc3,0xd4,0xe5,0xf6);suffix=(0x1a,0x2b,0x3c,0x4d,0x5e,0x6f)
        for i,(v,w) in enumerate(zip(payload,wanted)):
            save(out/('owner%d.before.private.bin'%i),bytes([prefix[i]])*32+v+bytes([suffix[i]])*32)
            save(out/('owner%d.expected.private.bin'%i),bytes([prefix[i]])*32+w+bytes([suffix[i]])*32)
            before.append(pin(out/('owner%d.before.private.bin'%i)));after.append(pin(out/('owner%d.expected.private.bin'%i)))
        result.update(status='REFERENCE_PASS_NATIVE_AUTHORIZED' if status==1 else 'REFERENCE_REFUSAL_NATIVE_NOT_AUTHORIZED',
            reference_status=int(status),D_changed_indices=np.flatnonzero(d!=1).tolist(),D_changed_values=d[d!=1].tolist(),
            original_regularization=p['selected_lambda'],transformed_regularizer_diagonal=(p['selected_lambda']*d*d).tolist(),
            A_scale=ascale,B_scale=bscale,congruence_roundtrip_exact=True,trace=trace,all_reference_gates_passed=status==1,
            input_abs_A_max=int(np.max(np.abs(aq))),input_abs_B_max=int(np.max(np.abs(bq))),view_bytes=[len(v) for v in payload])
        if status==1:
            ready={'schema':'hepta.wsp.diagonal-congruence-native-ready.r4','protocol_sha256':expected,'reference_status':1,
                'A_scale':ascale,'B_scale':bscale,'D':pin(out/'D.private.bin'),'owners_before':before,'owners_expected':after,
                'joined_build':joined,'trace':pin(out/'TRACE.private.json'),'native_calls':1}
            save(ROOT/'NATIVE_READY.private.json',ready);result['native_ready_sha256']=pin(ROOT/'NATIVE_READY.private.json')['sha256']
        for r in p['inputs'].values():checked(r)
    except BaseException as e:result['error']={'type':type(e).__name__,'message':str(e)};raise
    finally:
        result.update(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu);save(out/'RESULT.private.json',result)
        print(json.dumps({k:v for k,v in result.items() if k not in ['joined_build','trace','transformed_regularizer_diagonal']},sort_keys=True))

def run(ready_sha):
    import numpy as np
    ready_raw=(ROOT/'NATIVE_READY.private.json').read_bytes()
    if sha(ready_raw)!=ready_sha:raise ValueError('native-ready identity differs')
    ready=json.loads(ready_raw);p=read_protocol(ready['protocol_sha256']);inputs=p['inputs']
    if ready['reference_status']!=1:raise ValueError('reference did not authorize native dispatch')
    out=ROOT/'native_run_r4';out.mkdir(exist_ok=False);start,cpu=time.monotonic(),time.process_time()
    result={'schema':'hepta.wsp.diagonal-congruence-native-result.r4','status':'FAILED_OR_PARTIAL','native_dispatches':0,'native_returns':0,
        'native_verified':0,'copy_calls':0,'full_forward_batches':0,'feature_passes':0,'test_reads':0,'gradient_calls':0,'new_fits':0,'production_changes':0,'ready_sha256':ready_sha}
    save(out/'INVOCATION_STARTED.private.json',result)
    try:
        packed=Path(inputs['packed_source']['path']).parent;sys.path.insert(0,str(packed))
        import qualify_packed as qualify
        if qualify.review_build()!=ready['joined_build']:raise ValueError('native build changed')
        sys.path.insert(0,p['native_root']);from runtime_identity import load_qualified_runtime
        runner,result['runtime_identity']=load_qualified_runtime(p['compiler_root'])
        before=[checked(v) for v in ready['owners_before']];wanted=[checked(v) for v in ready['owners_expected']]
        owners=[(ctypes.c_ubyte*len(v)).from_buffer_copy(v) for v in before];args=[]
        for owner,length in zip(owners,p['views_bytes']):
            if not 0<length<=65536 or len(owner)!=length+64:raise ValueError('six-loan extent differs')
            args.extend([ctypes.addressof(owner)+32,length])
        signatures={ENTRY:{'abi':runner.BUFFER_PROFILE,'params':PARAMS,'returns':['u32']}}
        with runner._sealed_native_functions(checked(inputs['packed_elf']),signatures) as functions:
            save(out/'DISPATCH.private.json',{'entry':ENTRY,'expected_return':1,'views_bytes':p['views_bytes']});result['native_dispatches']=1
            stamp,cp=time.monotonic(),time.process_time();returned=int(functions[ENTRY](*args,N,R,512))
            result.update(native_returns=1,returned=returned,native_wall_seconds=time.monotonic()-stamp,native_cpu_seconds=time.process_time()-cp)
            actual=[bytes(v) for v in owners]
            for i,v in enumerate(actual):save(out/('owner%d.after.private.bin'%i),v)
            save(out/'RETURN.private.json',{'returned':returned,'owner_sha256':[sha(v) for v in actual]})
        if returned!=1 or actual!=wanted or actual[:3]!=before[:3]:raise ValueError('native full owners differ from frozen integer reference')
        result.update(native_verified=1,full_owner_reference_match=True,read_owners_unchanged=True)
        with np.load(io.BytesIO(checked(inputs['selected_normal_system'])),allow_pickle=False) as z:a,b,theta=[z[k].copy() for k in ['A','B','theta']]
        d=np.frombuffer(checked(ready['D']),dtype='<f8');native_z=np.frombuffer(actual[5][32:-32],dtype='<f8').reshape(N,R).copy()
        native_theta=d[:,None]*native_z*(ready['B_scale']/ready['A_scale'])
        error=float(np.max(np.abs(native_theta-theta)));align=1e-3*max(1.0,float(np.max(np.abs(theta))))
        defect=a@native_theta-b;denom=np.linalg.norm(a,np.inf)*np.linalg.norm(native_theta,np.inf)+np.linalg.norm(b,np.inf)
        backward=float(np.linalg.norm(defect,np.inf)/max(denom,np.finfo(float).tiny));delta=native_theta-theta
        result.update(max_abs_FP64_solution_error=error,FP64_alignment_gate=align,original_stationarity_scaled_inf=backward,
            original_stationarity_max_abs=float(np.max(np.abs(defect))),numerical_quadratic_gap_from_FP64=float(np.sum(delta*(a@delta))),
            original_coordinate_theta_norm_F=float(np.linalg.norm(native_theta)))
        save(out/'native_theta.private.f64le',native_theta.astype('<f8').tobytes())
        if error>align or backward>1e-6:
            result['status']='NATIVE_REFERENCE_PASS_ORIGINAL_OBJECTIVE_ALIGNMENT_REJECTED';return
        core=module('equil_core_r4',inputs['core']);pen=module('equil_pen_r4',inputs['pen'])
        with np.load(io.BytesIO(checked(inputs['parent'])),allow_pickle=False) as z:parent={k:z[k].copy() for k in z.files}
        mean=np.frombuffer(checked(inputs['normalizer_mean']),dtype='<f8');scale=np.frombuffer(checked(inputs['normalizer_scale']),dtype='<f8')
        planned=core.absorb(parent,native_theta,mean,scale);actual_bank={k:v.copy() for k,v in parent.items()}
        from native_chunks import NativeF64Chunks
        with NativeF64Chunks(compiler_root=p['compiler_root']) as copier:
            for key in ['mixed_W','mixed_b']:
                old=parent[key].tobytes();written=copier.replace_tensor(old,old,planned[key].tobytes())
                actual_bank[key]=np.frombuffer(written,dtype='<f8').reshape(parent[key].shape).copy()
            result['copy_calls']=len(copier.receipts);result['copy_receipts']=copier.receipts
        buffer=io.BytesIO();np.savez_compressed(buffer,**actual_bank);save(out/'native_plan_full13.private.npz',buffer.getvalue())
        with np.load(out/'native_plan_full13.private.npz',allow_pickle=False) as z:reloaded={k:z[k].copy() for k in z.files}
        with np.load(io.BytesIO(checked(inputs['selected_fp64_candidate'])),allow_pickle=False) as z:fp64_bank={k:z[k].copy() for k in z.files}
        if core.bank_identity(reloaded)!=core.bank_identity(planned):raise ValueError('whole artifact readback differs')
        if any(core.identity(reloaded[k])!=core.identity(parent[k]) for k in parent if k not in ['mixed_W','mixed_b']):raise ValueError('unchanged tensor differs')
        result['other_11_tensors_unchanged']=True;result['model_replays']={}
        for dataset in ['development','historical']:
            if dataset=='development':
                raw=checked(inputs['development']);xy=np.frombuffer(raw,dtype='<f4',offset=20,count=1495*40).reshape(1495,8,5)[:,:,:2].astype(np.float64)
                labels=np.frombuffer(raw,dtype=np.uint8,offset=20+1495*160).astype(np.int64)
            else:
                raw=checked(p['historical_test']);result['test_reads']+=1;data=np.loadtxt(io.BytesIO(raw),delimiter=',',dtype=np.int64)
                xy=data[:,:16].reshape(3498,8,2).astype(np.float64);labels=data[:,16]
            features=pen.features(xy)['mixed'];result['feature_passes']+=1;outputs={};qualities={}
            for name,bank in [('native',reloaded),('frozen_FP64',fp64_bank)]:
                scores=pen.logits(bank,'mixed',features);result['full_forward_batches']+=1;outputs[name]=scores;q=core.quality(scores,labels)
                save(out/(dataset+'.'+name+'.logits.private.f64le'),scores.astype('<f8').tobytes());save(out/(dataset+'.'+name+'.quality.private.json'),q)
                qualities[name]={k:q[k] for k in ['samples','correct','accuracy','mean_CE','mean_Brier','terminal_NDU']}
            result['model_replays'][dataset]={'quality':qualities,'max_abs_logit_difference':float(np.max(np.abs(outputs['native']-outputs['frozen_FP64']))),
                'argmax_disagreements':int(np.sum(outputs['native'].argmax(1)!=outputs['frozen_FP64'].argmax(1)))}
        if (result['copy_calls'],result['feature_passes'],result['full_forward_batches'])!=(10,2,4):raise ValueError('predeclared execution counts differ')
        for row in inputs.values():checked(row)
        result.update(status='NATIVE_SAME_OBJECTIVE_SOLVE_FULL_ARTIFACT_AND_HISTORICAL_REPLAY_COMPLETED',frozen_inputs_unchanged=True,
            candidate=pin(out/'native_plan_full13.private.npz'),historical_replay_not_new_blind=True,post_test_selection=False)
    except BaseException as e:result['error']={'type':type(e).__name__,'message':str(e)};raise
    finally:
        result.update(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu);save(out/'RESULT.private.json',result)
        print(json.dumps({k:v for k,v in result.items() if k not in ['copy_receipts','runtime_identity']},sort_keys=True))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['prepare','reference','run']);parser.add_argument('--r1',type=Path);parser.add_argument('--sha256');args=parser.parse_args()
    if not all(os.environ.get(k)=='1' for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']):raise ValueError('single-thread environment required')
    def timeout(signum,frame):raise TimeoutError('fixed stage wall budget exhausted')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(300)
    if args.action=='prepare':prepare(args.r1.resolve())
    elif args.action=='reference':reference(args.sha256)
    else:run(args.sha256)
