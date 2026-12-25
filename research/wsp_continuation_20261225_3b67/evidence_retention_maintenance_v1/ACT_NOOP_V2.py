"""Versioned ACT2 return-retention maintenance; requires a new execution protocol."""
from pathlib import Path
import argparse, ast, hashlib, importlib.util, json, math, os, resource, signal
import stat, struct, sys, time, traceback, types

COUNTS = dict(head_intents=0, head_returned=0, base_hook_returns=0,
    versioned_inference_calls=0, label_files_opened=0, full_encoder_calls=0,
    backward_calls=0, optimizer_steps=0, model_parameters_changed=0, broker_calls=0)

def need(value, message):
    if not value: raise ValueError(message)

def pin(raw):
    return {'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}

def read(path, expected, cap):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as stream:
        before=os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size<=cap,'bounded regular source')
        raw=stream.read(cap+1);after=os.fstat(stream.fileno())
    need(all(getattr(before,k)==getattr(after,k) for k in
        ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable source')
    need(pin(raw)==expected,'source pin:'+str(path))
    return raw

def save(root,name,value,binary=False):
    raw=value if binary else (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    need(len(raw)<=512*1024,'output file bound')
    with (root/name).open('xb') as stream:stream.write(raw)
    return pin(raw)

def adapter_part(raw,name,descriptor):
    size=struct.unpack_from('<Q',raw)[0]
    need(0<size<len(raw)-8,'adapter header')
    item=json.loads(raw[8:8+size])[name]
    need(item['dtype']=='F32' and item['shape']==descriptor['shape'],'adapter shape')
    lo,hi=item['data_offsets'];body=raw[8+size+lo:8+size+hi]
    need(pin(body)=={k:descriptor[k] for k in ('bytes','sha256')},'adapter words')
    return body

def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module
    spec.loader.exec_module(module)
    return module

def base_parts(path,contract):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as stream:
        before=os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size==contract['file_bytes'],'base extent')
        size=struct.unpack('<Q',stream.read(8))[0]
        need(0<size<=131072,'bounded base header')
        raw_header=stream.read(size);header=json.loads(raw_header);parts={}
        for name,expected in contract['selected'].items():
            item=header[name];lo,hi=item['data_offsets']
            need(item['dtype']==expected['dtype'] and item['shape']==expected['shape'],'base shape')
            need(0<=lo<hi<=before.st_size-8-size and hi-lo==expected['bytes'],'base range')
            stream.seek(8+size+lo);raw=stream.read(hi-lo)
            need(pin(raw)=={k:expected[k] for k in ('bytes','sha256')},'base tensor pin')
            parts[name]=raw
        after=os.fstat(stream.fileno())
    need(all(getattr(before,k)==getattr(after,k) for k in
        ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable base')
    return parts,dict(header=pin(raw_header),selected_payload_bytes=sum(map(len,parts.values())),
        total_read_bytes=8+size+sum(map(len,parts.values())),whole_base_rehashed=False)

def loaded_libm():
    paths=set()
    for line in Path('/proc/self/maps').read_text().splitlines():
        fields=line.split()
        if len(fields)>=6 and Path(fields[-1]).name.startswith('libm.so'):
            paths.add(fields[-1])
    need(len(paths)<=2,'bounded libm identity')
    result=[]
    for name in sorted(paths):
        p=Path(name);s=p.stat();need(s.st_size<=4*1024**2,'libm identity bound')
        raw=p.read_bytes();after=p.stat()
        need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==
             (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),'stable libm')
        result.append({'path':name,**pin(raw),'mtime_ns':str(s.st_mtime_ns),'ctime_ns':str(s.st_ctime_ns)})
    return {'glibc':os.confstr('CS_GNU_LIBC_VERSION'),'loaded_libm':result,
            'pow_error_bound_proven':False}

def tensor_words(torch,tensor):
    need(tensor.dtype==torch.float32 and tensor.device.type=='cpu','F32 CPU words')
    return tensor.detach().contiguous().view(torch.uint8).numpy().tobytes()

def replay(protocol,here,output,result):
    load_module('wsp_retention_io',here/'wsp_retention_io.py')
    retention=load_module('wsp_head_return_retention',here/'head_return_retention.py')
    snapshots=load_module('wsp_tensor_return_snapshot',here/'tensor_return_snapshot.py')
    paths=protocol['paths'];pins=protocol['input_files']
    original=Path(paths['original_inputs']);raw_root=Path(paths['raw_outputs'])
    plan=json.loads(read(original/'INPUT_PLAN.json',pins['INPUT_PLAN.json'],256*1024))
    manifest=json.loads(read(raw_root/'RAW_OUTPUT_MANIFEST.json',pins['RAW_OUTPUT_MANIFEST.json'],512*1024))
    candidate=json.loads(read(original/'child_candidate.json',pins['child_candidate.json'],256*1024))
    adapter=read(original/'child_adapter.safetensors',pins['child_adapter.safetensors'],16384)
    reference=json.loads(read(original/'REFERENCE_NUMERIC_PROFILE.json',pins['REFERENCE_NUMERIC_PROFILE.json'],32768))
    need(candidate['candidate_id']==protocol['candidate_id']==plan['arms']['child']['candidate_id'],'candidate identity')
    need([r['index'] for r in plan['rows']]==list(range(72)),'fixed input axis')
    need(manifest['schema']=='paired72-raw-manifest-v1' and len(manifest['files'])==1296,'old raw seal')
    records={(r['index'],r['channel']):r for r in manifest['files'] if r['arm']=='child'
             and r['channel'] in ('act2_input','action_logits')}
    need(len(records)==144,'complete child ACT raw records')
    for key,r in records.items():
        need(r['name']==f'child_{key[0]:03d}_{key[1]}.f32le.bin','fixed raw member names')
    parameters={key:adapter_part(adapter,key,plan['arms']['child']['tensor_words'][key])
                for key in ('model.act_head.2.A','model.act_head.2.B')}
    base,result['base_read']=base_parts(paths['base'],protocol['base_contract'])
    sys.path[:0]=[paths['overlay'],paths['torch_package'],'/usr/lib/python3/dist-packages']
    os.environ.update(OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',NUMEXPR_NUM_THREADS='2',
        MALLOC_ARENA_MAX='2',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
        CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1',ROCR_VISIBLE_DEVICES='-1')
    import torch
    import numpy
    need(str(torch.__version__)==reference['torch']==protocol['torch'],'original Torch version')
    need(numpy.__version__==protocol['numpy'] and sys.version==reference['python'],'original numeric producer')
    torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.set_default_dtype(torch.float32)
    need(torch.set_flush_denormal(False),'gradual underflow request supported')
    torch.backends.fp32_precision='ieee'
    for name in ('matmul','conv','rnn'):getattr(torch.backends.mkldnn,name).fp32_precision='ieee'
    observed={'torch':str(torch.__version__),'numpy':numpy.__version__,'python':sys.version,
        'intraop_threads':torch.get_num_threads(),'interop_threads':torch.get_num_interop_threads(),
        'cpu_capability':torch.backends.cpu.get_cpu_capability(),
        'mkldnn_enabled':torch.backends.mkldnn.enabled,'mkldnn_deterministic':torch.backends.mkldnn.deterministic,
        'deterministic_algorithms_enabled':torch.are_deterministic_algorithms_enabled(),
        'autocast_cpu_enabled':torch.is_autocast_enabled('cpu'),'default_dtype':str(torch.get_default_dtype()),
        'generic_fp32_precision':torch.backends.fp32_precision}
    for key in observed:
        if key not in ('numpy',):need(observed[key]==reference[key],'old relevant profile:'+key)
    result['numeric_profile']=observed;result['libm_identity']=loaded_libm()
    package=types.ModuleType('frozen_act');package.__path__=[str(here/'reference')]
    sys.modules['frozen_act']=package
    integrity=load_module('frozen_act.integrity',here/'reference/integrity.py')
    inference=load_module('frozen_act.resident_action_v2_research',here/'reference/resident_action_v2_research.py')
    tree=ast.parse((here/'reference/resident_model.py').read_text())
    nodes=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='MaskedActionLinear']
    need(len(nodes)==1,'original class closure')
    namespace={'torch':torch,'nn':torch.nn,'F':torch.nn.functional,'ContractError':integrity.ContractError}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'original_MaskedActionLinear','exec'),namespace)
    linear=torch.nn.Linear(256,2,dtype=torch.float32)
    with torch.no_grad():
        for name,param in [('weight',linear.weight),('bias',linear.bias)]:
            param.copy_(torch.frombuffer(bytearray(base['act_head.2.'+name]),dtype=torch.float16).reshape(param.shape).float())
    layer=namespace['MaskedActionLinear'](linear)
    with torch.no_grad():
        for name in ('A','B'):
            getattr(layer,name).copy_(torch.frombuffer(bytearray(parameters['model.act_head.2.'+name]),dtype=torch.float32).reshape(getattr(layer,name).shape))
    layer.eval().requires_grad_(False)
    before={n:pin(tensor_words(torch,p)) for n,p in layer.named_parameters()}
    result['actual_parameter_words']=before
    captured=[]
    def hook(_module,_args,value):
        COUNTS['base_hook_returns']+=1;captured.append(value.detach().clone())
    handle=layer.base.register_forward_hook(hook)
    rows=[];base_words=[];replay_words=[];feature_words=[];returned=[]
    try:
        for index in range(72):
            feature_pin=records[index,'act2_input'];logit_pin=records[index,'action_logits']
            feature=read(raw_root/feature_pin['name'],{k:feature_pin[k] for k in ('bytes','sha256')},1024)
            expected=read(raw_root/logit_pin['name'],{k:logit_pin[k] for k in ('bytes','sha256')},8)
            need(len(feature)==1024 and len(expected)==8,'fixed F32 extents')
            x=torch.frombuffer(bytearray(feature),dtype=torch.float32).reshape(1,256)
            need(bool(torch.isfinite(x).all()),'finite cached input')
            captured.clear();COUNTS['head_intents']+=1
            with torch.no_grad():actual=layer(x)
            COUNTS['head_returned']+=1
            retained=retention.retain_then_validate(output,index,actual,captured,
                {'input':pin(feature),'saved_logits':pin(expected),'parameter_words_before':before,
                 'counts_at_return':dict(COUNTS)},
                describe=lambda value:snapshots.describe(torch,value),
                encode=lambda value:snapshots.encode(torch,value),
                validate=lambda:need(len(captured)==1 and list(actual.shape)==[1,2] and bool(torch.isfinite(actual).all()),'single finite head result'))
            result.setdefault('head_return_prefixes',[]).append(retained)
            actual_raw=tensor_words(torch,actual);base_raw=tensor_words(torch,captured[0])
            rows.append({'index':index,'role':'PRICE_KEEP' if index<32 else 'ACT_EXPOSED',
                'input':pin(feature),'saved_logits':pin(expected),'replay_logits':pin(actual_raw),
                'base_logits':pin(base_raw),'byte_equal':actual_raw==expected,
                'word_mismatches':sum(actual_raw[j:j+4]!=expected[j:j+4] for j in (0,4))})
            base_words.append(base_raw);replay_words.append(actual_raw);feature_words.append(feature)
            returned.append(actual.detach().clone())
    finally:handle.remove()
    after={n:pin(tensor_words(torch,p)) for n,p in layer.named_parameters()}
    need(after==before,'original head words unchanged')
    result['parameter_words_unchanged']=True
    result['rows']=rows;result['all_72_noop_word_equal']=all(r['byte_equal'] for r in rows)
    result['artifacts']={
        'BASE_LOGITS.private.f32le':save(output,'BASE_LOGITS.private.f32le',b''.join(base_words),True),
        'REPLAY_LOGITS.private.f32le':save(output,'REPLAY_LOGITS.private.f32le',b''.join(replay_words),True),
        'ACT256.private.f32le':save(output,'ACT256.private.f32le',b''.join(feature_words),True),
        'BASE_ACT_WEIGHT.private.f32le':save(output,'BASE_ACT_WEIGHT.private.f32le',tensor_words(torch,linear.weight),True),
        'BASE_ACT_BIAS.private.f32le':save(output,'BASE_ACT_BIAS.private.f32le',tensor_words(torch,linear.bias),True),
        'CHILD_A.private.f32le':save(output,'CHILD_A.private.f32le',parameters['model.act_head.2.A'],True),
        'CHILD_B.private.f32le':save(output,'CHILD_B.private.f32le',parameters['model.act_head.2.B'],True)}
    need(result['all_72_noop_word_equal'],'NOOP mismatch: do not select another backend or fit')
    label_raw=read(original/'LABELS.private.json',pins['LABELS.private.json'],32768)
    COUNTS['label_files_opened']+=1;labels=json.loads(label_raw)
    need(labels['schema']=='original72-frozen-labels-v1','original label schema')
    need(labels['capture_manifest_sha256']==protocol['label_binding']['capture_manifest_sha256'] and
         labels['original_index_sha256']==protocol['label_binding']['original_index_sha256'],'original label binding')
    need([r['index'] for r in labels['rows']]==list(range(72)),'original label axis')
    need(all(r['role']==('PRICE' if i<32 else 'ACT') for i,r in enumerate(labels['rows'])),'original label roles')
    selected=labels['rows'][32:]
    need(sum(r['parent_correct'] is True for r in selected)==20 and
         sum(r['parent_correct'] is False for r in selected)==20,'original ACT40 balance')
    profile=candidate['action_training_profile'];need(profile['profile_id']==protocol['action_profile_id'],'frozen temperature profile')
    observations=[]
    for index,logits in enumerate(returned):
        report=inference.v2_action_inference(logits,profile);COUNTS['versioned_inference_calls']+=1
        probability=report['action_correct_probs'][0] if report['action_correct_probs'] is not None else None
        item={'index':index,'role':'PRICE_KEEP' if index<32 else 'ACT_EXPOSED',
            'raw_action':int(logits.argmax(-1).item()),'v2_ACT_probability':probability,
            'recommendation':report['recommendations'][0],'inference_report':report}
        if index>=32:
            parent_correct=selected[index-32]['parent_correct'];target=int(not parent_correct)
            item.update(parent_correct=parent_correct,target=target,
                raw_correct=item['raw_action']==target)
        observations.append(item)
    result['v2_observations']=observations
    act=observations[32:];covered=[r for r in act if r['v2_ACT_probability'] is not None]
    def cost(row,action):
        return 0.5 if action==1 else (0.0 if row['parent_correct'] else 3.0)
    proposed=[(r,0 if r['recommendation']=='RESEARCH_ONLY_ACT_CANDIDATE' else 1) for r in act]
    result['diagnostic_ACT40']={'count':40,'already_exposed':True,'labels_redefined':False,
        'raw_correct':sum(r['raw_correct'] for r in act),
        'raw_diagnostic_cost_mean':sum(cost(r,r['raw_action']) for r in act)/40,
        'recommendation_diagnostic_cost_mean':sum(cost(r,a) for r,a in proposed)/40,
        'v2_covered':len(covered),'v2_abstentions':40-len(covered),
        'v2_Brier_on_covered':sum((r['v2_ACT_probability']-int(r['parent_correct']))**2 for r in covered)/len(covered) if covered else None,
        'v2_NLL_on_covered':sum(-math.log(r['v2_ACT_probability'] if r['parent_correct'] else 1-r['v2_ACT_probability']) for r in covered)/len(covered) if covered else None,
        'cost_meaning':'parent correctness ACT/ESCALATE diagnostic; not financial/trading/NDU return',
        'PRICE32_used_as_ACT_labels':False}
    need(COUNTS['head_returned']==COUNTS['base_hook_returns']==COUNTS['versioned_inference_calls']==72,'fixed replay counts')
    result['budget_scope']={'new_budget_or_candidate_created':False,
        'historical_training_reference':'old job parent restored once before PRICE; unchanged during ACT',
        'prospective_child_reference_requires_separate_protocol':True,
        'legacy_norm_report_universal_error_bound_established':False,
        'backend_arithmetic_contract_established':False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();here=Path(__file__).resolve().parent
    raw=args.protocol.read_bytes();protocol=json.loads(raw)
    need(protocol.get('retention_profile')=='hepta.act-head-return-retention.v1','separate retention protocol required')
    need({'ACT_NOOP_V2.py','wsp_retention_io.py','head_return_retention.py','tensor_return_snapshot.py'}<=set(protocol['source_files']),'complete maintenance source pins required')
    for name,expected in protocol['source_files'].items():read(here/name,expected,128*1024)
    need(sys.flags.isolated and sys.flags.no_site,'isolated original interpreter')
    need(not any(n in sys.modules for n in ['torch','numpy']),'no unbound earlier imports')
    sys.dont_write_bytecode=True;os.umask(0o077)
    args.output.mkdir(parents=True,exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(90,91));resource.setrlimit(resource.RLIMIT_AS,(4<<30,4<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    permitted=sorted(os.sched_getaffinity(0));need(len(permitted)>=2,'two original CPU threads available')
    os.sched_setaffinity(0,set(permitted[:2]))
    def expire(*_):raise TimeoutError('fixed NOOP wall budget')
    signal.signal(signal.SIGALRM,expire);signal.alarm(120)
    def audit(event,_args):
        if event in ('socket.connect','socket.connect_ex','socket.bind','socket.getaddrinfo',
                     'subprocess.Popen','os.posix_spawn','os.fork','os.forkpty'):
            raise RuntimeError('NOOP_NETWORK_OR_CHILD_PROCESS_FORBIDDEN:'+event)
    sys.addaudithook(audit)
    began=time.perf_counter();cpu=time.process_time()
    result={'schema':'hepta.act-head-real-cache-noop.retention-v2','status':'running',
        'retention_profile':protocol['retention_profile'],
        'protocol':pin(raw),'source':pin(Path(__file__).read_bytes()),'counts':COUNTS,
        'scope':'real final ACT layer only; cached child ACT256; no full Laya forward',
        'new_policy_or_model_quality_improvement_claim':False,'holdout_claim':False,
        'live_files_modified':False,'old_event_or_evidence_overwritten':False}
    try:
        mem={k:int(v.split()[0])*1024 for k,v in (line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())}
        result['resources']={'MemAvailable':mem['MemAvailable'],'affinity':sorted(os.sched_getaffinity(0)),
            'RLIMIT_AS':list(resource.getrlimit(resource.RLIMIT_AS)),'RLIMIT_CPU':list(resource.getrlimit(resource.RLIMIT_CPU))}
        need(mem['MemAvailable']>=3*(1<<30),'host headroom before Torch import')
        replay(protocol,here,args.output,result);result['status']='passed'
    except BaseException as error:
        result.update(status='failed',error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
    signal.alarm(0)
    result.update(wall_seconds_before_serialization=time.perf_counter()-began,
        cpu_seconds_before_serialization=time.process_time()-cpu,
        max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    saved=save(args.output,'RESULT.json',result)
    print(json.dumps({'status':result['status'],'result':saved,'counts':COUNTS,
        'wall_seconds_total':time.perf_counter()-began,'cpu_seconds_total':time.process_time()-cpu},sort_keys=True),flush=True)
    return 0 if result['status']=='passed' else 1

if __name__=='__main__':raise SystemExit(main())
