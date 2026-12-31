"""One frozen six-loan HIA solve of the selected actual TRAIN normal system."""
import argparse
import ctypes
import hashlib
import io
import json
import math
import os
from pathlib import Path
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
Q, N, R, TOL = 1 << 28, 161, 10, 512
ENTRY = 'ridge_q28_packed161'
PARAMS = ['readbuf', 'readbuf', 'readbuf', 'mutbuf', 'mutbuf', 'mutbuf', 'usize', 'usize', 'usize']


def sha(raw): return hashlib.sha256(raw).hexdigest()


def save(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def pin(path):
    p = Path(path); raw = p.read_bytes()
    return {'path': str(p.resolve()), 'bytes': len(raw), 'sha256': sha(raw)}


def checked(record):
    raw = Path(record['path']).read_bytes()
    if len(raw) != record['bytes'] or sha(raw) != record['sha256']:
        raise ValueError('frozen input identity differs')
    return raw


def power_scale(array, np):
    return 2.0 ** max(0, math.ceil(math.log2(max(1.0, float(np.max(np.abs(array)))))))


def prepare(selection_sha):
    import numpy as np
    source_protocol = json.loads((ROOT/'FIT_PROTOCOL.private.json').read_bytes())
    selection_record = pin(ROOT/'fit_r1/FROZEN_SELECTION.private.json')
    if selection_record['sha256'] != selection_sha:
        raise ValueError('selection SHA differs')
    selection = json.loads(checked(selection_record))
    if selection['fit_protocol_sha256'] != pin(ROOT/'FIT_PROTOCOL.private.json')['sha256']:
        raise ValueError('fit protocol changed')
    selected = selection['families']['margin_projection']
    if selected['fallback_to_parent']:
        raise ValueError('no selected analytic candidate: no native planning call authorized')
    out = ROOT/'native_prepare_r1'; out.mkdir(exist_ok=False)
    inputs = dict(source_protocol['inputs'])
    inputs.update(native_driver=pin(__file__), fit_protocol=pin(ROOT/'FIT_PROTOCOL.private.json'),
                  frozen_selection=selection_record, selected_normal_system=selected['normal_system'],
                  train_design=pin(ROOT/'fit_r1/TRAIN_design.private.f64le'),
                  normalizer_mean=pin(ROOT/'fit_r1/normalizer_mean.private.f64le'),
                  normalizer_scale=pin(ROOT/'fit_r1/normalizer_scale.private.f64le'))
    packed = Path(inputs['packed_source']['path']).parent
    for name in ['original65_generator.py', 'generate_packed.py', 'build.py', 'qualify_packed.py',
                 'cases_packed.py', 'SOURCE_DERIVATION.public.json', 'build_v1/core.json',
                 'build_v1/ridge_q28_packed161.o', 'build_v1/ridge_q28_packed161.hepta',
                 'build_v1/build.py', 'build_v1/generate_packed.py', 'build_v1/original65_generator.py']:
        inputs['packed/'+name] = pin(packed/name)
    inputs['compiler_entry'] = pin(Path(source_protocol['compiler_root'])/'hepta/hia_program_native.py')
    for row in inputs.values(): checked(row)
    sys.path.insert(0, str(packed))
    import dense_reference as reference
    import qualify_packed as qualification
    for name, module in [('dense_reference.py', reference), ('qualify_packed.py', qualification)]:
        if Path(module.__file__).resolve() != (packed/name).resolve():
            raise ValueError('reference/build reviewer import origin differs')
    joined = qualification.review_build()
    with np.load(io.BytesIO(checked(selected['normal_system'])), allow_pickle=False) as archive:
        a, b, theta = [archive[k].copy() for k in ['A', 'B', 'theta']]
    if a.shape != (N,N) or b.shape != theta.shape or b.shape != (N,R) or not all(np.isfinite(v).all() for v in [a,b,theta]):
        raise ValueError('actual full normal system shape/domain differs')
    if not np.array_equal(a, a.T):
        raise ValueError('do not silently discard a differing dense upper triangle')
    ascale, bscale = power_scale(a,np), power_scale(b,np)
    aq = np.rint((a/ascale)*Q).astype('<i8'); bq = np.rint((b/bscale)*Q).astype('<i8')
    if np.max(np.abs(aq)) > Q or np.max(np.abs(bq)) > Q or not np.array_equal(aq,aq.T):
        raise ValueError('fixed power-of-two quantization domain differs')
    save(out/'A_quantized_dense.private.i64le',aq.tobytes()); save(out/'B_quantized.private.i64le',bq.tobytes())
    poison = b'\xd3' * ((N*N+N*R)*8)
    reference_start = time.monotonic()
    status, scratch, solution = reference.fixed_ldlt(aq.ravel().tolist(), bq.ravel().tolist(), N, R, TOL, reference.unpack_ints(poison))
    reference_seconds = time.monotonic()-reference_start
    packed_a = reference.pack_ints(int(aq[i,j]) for i in range(N) for j in range(i+1))
    packed_scratch = reference.pack_ints([scratch[i*N+j] for i in range(N) for j in range(i+1)]+scratch[N*N:])
    scratch_size = (N*(N+1)//2+N*R)*8
    payloads = [packed_a[:65536],packed_a[65536:],bq.tobytes(),b'\xd3'*65536,b'\xd3'*(scratch_size-65536),b'\xe7'*(N*R*8)]
    expected = list(payloads)
    if status in [1,5,6,7]:
        expected[3], expected[4] = packed_scratch[:65536], packed_scratch[65536:]
    if status == 1: expected[5] = reference.pack_solution(solution)
    prefixes, suffixes = (0xa1,0xb2,0xc3,0xd4,0xe5,0xf6),(0x1a,0x2b,0x3c,0x4d,0x5e,0x6f)
    owners=[]; expected_owners=[]
    for i,(value,wanted) in enumerate(zip(payloads,expected)):
        before=bytes([prefixes[i]])*32+value+bytes([suffixes[i]])*32
        after=bytes([prefixes[i]])*32+wanted+bytes([suffixes[i]])*32
        save(out/('owner%d.before.private.bin'%i),before);save(out/('owner%d.expected.private.bin'%i),after)
        owners.append(pin(out/('owner%d.before.private.bin'%i)));expected_owners.append(pin(out/('owner%d.expected.private.bin'%i)))
    x=np.frombuffer(checked(inputs['train_design']),dtype='<f8').reshape(1000,161)
    zero_columns=np.flatnonzero(np.all(x==0.0,axis=0)).tolist()
    isolation=[]
    for i in zero_columns:
        other=np.delete(a[i],i)
        isolation.append({'index':i,'actual_A_diagonal':float(a[i,i]),'off_diagonal_all_zero':bool(np.all(other==0.0)),
                          'quantized_diagonal':int(aq[i,i]),'below_native_minimum':bool(aq[i,i]<(1<<16))})
    protocol={'schema':'hepta.wsp.actual-projection-native-planner.r1','inputs':inputs,
              'compiler_root':source_protocol['compiler_root'],'native_root':str(Path(inputs['wrapper']['path']).parent),
              'joined_build':joined,'n':N,'r':R,'Q':Q,'tolerance':TOL,'native_min_pivot':1<<16,'native_max_intermediate':8*Q,
              'family':'margin_projection','selected_lambda':selected['lambda'],'selection_sha256':selection_sha,
              'scaling_rule':'independent smallest power of two >= max(1,maxabs(input)); RNE Q28; no adaptive retries',
              'A_scale':ascale,'B_scale':bscale,'unscale_solution_factor':bscale/ascale,
              'A_quantization_max_abs':float(np.max(np.abs(aq.astype(float)/Q-a/ascale))),
              'B_quantization_max_abs':float(np.max(np.abs(bq.astype(float)/Q-b/bscale))),
              'views':[(i,32,len(v)) for i,v in enumerate(payloads)],'owners_before':owners,'owners_expected':expected_owners,
              'expected_return':int(status),'reference_seconds':reference_seconds,'native_calls':1,'test_reads':0,'gradient_calls':0,
              'original_zero_TRAIN_columns':isolation,'alignment_gate':'maxabs(unscaled_native - frozen_FP64_theta) <= 1e-3 * max(1,maxabs(frozen_FP64_theta))',
              'on_aligned_success':'one separate full13tensor native-copy artifact and one1495-row real forward; numerical diagnostic only, no reselection',
              'on_normal_refusal':'preserve all six actual owners; read owners and complete output unchanged; stop without retry or candidate substitution',
              'max_extra_copy_calls_if_success':10,'source_checkpoint_writes':0,'production_adoption':False,'wall_seconds':300}
    for row in inputs.values():checked(row)
    save(ROOT/'NATIVE_PROTOCOL.private.json',protocol)
    print(json.dumps({'status':'FROZEN','protocol_sha256':pin(ROOT/'NATIVE_PROTOCOL.private.json')['sha256'],
                      'expected_return':status,'A_scale':ascale,'B_scale':bscale,'isolated_zero_columns':isolation}))


def run(protocol_sha):
    import numpy as np
    raw=(ROOT/'NATIVE_PROTOCOL.private.json').read_bytes()
    if sha(raw)!=protocol_sha:raise ValueError('native frozen protocol differs')
    p=json.loads(raw); inputs=p['inputs']
    for row in inputs.values():checked(row)
    out=ROOT/'native_run_r1';out.mkdir(exist_ok=False)
    start,cpu=time.monotonic(),time.process_time()
    result={'schema':'hepta.wsp.actual-projection-native-result.r1','protocol_sha256':protocol_sha,
            'status':'FAILED_OR_PARTIAL','native_dispatches':0,'native_returns':0,'native_verified':0,
            'copy_calls':0,'full_forward_batches':0,'test_reads':0,'production_adoption':False}
    save(out/'INVOCATION_STARTED.private.json',{'protocol_sha256':protocol_sha,'pid':os.getpid(),'native_dispatches':0})
    def timeout(signum, frame):raise TimeoutError('fixed 300-second native attempt budget')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(300)
    try:
        packed=Path(inputs['packed_source']['path']).parent;sys.path.insert(0,str(packed))
        import qualify_packed as qualification
        if qualification.review_build()!=p['joined_build']:raise ValueError('build binding differs')
        sys.path.insert(0,p['native_root'])
        from runtime_identity import load_qualified_runtime
        runner,runtime=load_qualified_runtime(p['compiler_root']);result['runtime_identity']=runtime
        before=[checked(v) for v in p['owners_before']]; expected=[checked(v) for v in p['owners_expected']]
        owners=[(ctypes.c_ubyte*len(v)).from_buffer_copy(v) for v in before]
        args=[]
        for owner,offset,length in p['views']:
            if not 0<length<=65536 or offset+length>len(before[owner])-32:raise ValueError('loan extent differs')
            args.extend([ctypes.addressof(owners[owner])+offset,length])
        signatures={ENTRY:{'abi':runner.BUFFER_PROFILE,'params':PARAMS,'returns':['u32']}}
        with runner._sealed_native_functions(checked(inputs['packed_elf']),signatures) as functions:
            save(out/'DISPATCH.private.json',{'entry':ENTRY,'views':p['views'],'expected_return':p['expected_return']})
            result['native_dispatches']+=1; native_start,native_cpu=time.monotonic(),time.process_time()
            returned=int(functions[ENTRY](*args,N,R,TOL))
            result.update(native_returns=1,returned=returned,native_wall_seconds=time.monotonic()-native_start,
                          native_cpu_seconds=time.process_time()-native_cpu)
            observed=[bytes(v) for v in owners]
            for i,v in enumerate(observed):save(out/('owner%d.after.private.bin'%i),v)
            result['owner_sha256']=[sha(v) for v in observed]
            save(out/'RETURN.private.json',{k:v for k,v in result.items() if k!='runtime_identity'})
        if returned!=p['expected_return'] or observed!=expected:raise ValueError('native differs from pre-frozen independent integer reference')
        if observed[:3]!=before[:3]:raise ValueError('read owner changed')
        if returned!=1 and observed[5]!=before[5]:raise ValueError('refused output owner changed')
        result.update(native_verified=1,full_owner_reference_match=True,read_owners_unchanged=True,
                      output_unchanged=observed[5]==before[5])
        if returned!=1:
            result.update(status='EXPECTED_NATIVE_NUMERICAL_REFUSAL_NO_CANDIDATE',abi_status=returned>>32,core_status=returned&0xffffffff,
                          fp64_solution_alignment_performed=False,planner_blocker='Unmodified packed Q28 gates refused the frozen actual TRAIN normal system; no gate changes or retry.')
        else:
            with np.load(io.BytesIO(checked(inputs['selected_normal_system'])),allow_pickle=False) as archive:
                a,b,theta=[archive[k].copy() for k in ['A','B','theta']]
            native_theta=np.frombuffer(observed[5][32:-32],dtype='<f8').reshape(N,R).copy()*p['unscale_solution_factor']
            error=float(np.max(np.abs(native_theta-theta)));gate=1e-3*max(1.0,float(np.max(np.abs(theta))))
            result.update(fp64_solution_alignment_performed=True,max_abs_solution_error=error,alignment_gate=gate,
                          original_residual_max_abs=float(np.max(np.abs(a@native_theta-b))))
            save(out/'native_theta.private.f64le',native_theta.astype('<f8').tobytes())
            if error>gate:
                result['status']='NATIVE_ARITHMETIC_MATCHES_REFERENCE_BUT_FP64_ALIGNMENT_REJECTED'
            else:
                import analytic_projection as experiment
                core=experiment.module('native_selected_core',inputs['core']);pen=experiment.module('native_selected_pen',inputs['pen'])
                with np.load(io.BytesIO(checked(inputs['parent'])),allow_pickle=False) as archive:parent={k:archive[k].copy() for k in archive.files}
                mean=np.frombuffer(checked(inputs['normalizer_mean']),dtype='<f8');scale=np.frombuffer(checked(inputs['normalizer_scale']),dtype='<f8')
                planned=core.absorb(parent,native_theta,mean,scale);actual={k:v.copy() for k,v in parent.items()}
                from native_chunks import NativeF64Chunks
                with NativeF64Chunks(compiler_root=p['compiler_root']) as copier:
                    for key in ['mixed_W','mixed_b']:
                        old=parent[key].tobytes();written=copier.replace_tensor(old,old,planned[key].tobytes())
                        actual[key]=np.frombuffer(written,dtype='<f8').reshape(parent[key].shape).copy()
                    result['copy_receipts']=copier.receipts;result['copy_calls']=len(copier.receipts)
                candidate=out/'native_plan_full13.private.npz'
                buffer=io.BytesIO();np.savez_compressed(buffer,**actual);save(candidate,buffer.getvalue())
                with np.load(candidate,allow_pickle=False) as archive:reloaded={k:archive[k].copy() for k in archive.files}
                if core.bank_identity(reloaded)!=core.bank_identity(planned):raise ValueError('native full model readback differs')
                if any(core.identity(reloaded[k])!=core.identity(parent[k]) for k in parent if k not in ['mixed_W','mixed_b']):raise ValueError('other tensor changed')
                dev=checked(inputs['development']);xy=np.frombuffer(dev,dtype='<f4',offset=20,count=1495*40).reshape(1495,8,5)[:,:,:2].astype(np.float64)
                labels=np.frombuffer(dev,dtype=np.uint8,offset=20+1495*160).astype(np.int64)
                features=pen.features(xy)['mixed'];scores=pen.logits(reloaded,'mixed',features);result['full_forward_batches']+=1
                save(out/'native_plan_development.logits.private.f64le',scores.astype('<f8').tobytes());save(out/'native_plan_development.quality.private.json',core.quality(scores,labels))
                result.update(status='NATIVE_PLAN_ALIGNED_AND_FULL_MODEL_REPLAYED_DIAGNOSTIC_ONLY',candidate=pin(candidate),other_11_tensors_unchanged=True)
        for row in inputs.values():checked(row)
        result['frozen_inputs_unchanged']=True
    except BaseException as error:
        result['error']={'type':type(error).__name__,'message':str(error)}
        raise
    finally:
        signal.alarm(0);result.update(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu)
        save(out/'RESULT.private.json',result)
        print(json.dumps({k:v for k,v in result.items() if k not in ['runtime_identity','copy_receipts']},sort_keys=True))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['prepare','run']);parser.add_argument('--sha256',required=True);args=parser.parse_args()
    if not all(os.environ.get(k)=='1' for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']):raise ValueError('single-thread BLAS environment required')
    if args.action=='prepare':prepare(args.sha256)
    else:run(args.sha256)
