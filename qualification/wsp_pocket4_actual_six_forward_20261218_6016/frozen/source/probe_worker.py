"""Six frozen offline checkpoint forwards. No optimizer, patch, trade or fresh-data claim."""
from pathlib import Path
import argparse, hashlib, json, math, os, platform, resource, stat, sys, time, traceback
START=time.monotonic()
COUNTS={'full_forward_attempts':0,'full_forward_completed':0,'encoder_calls':0,'last_price_layer_replays':0,'last_act_layer_replays':0,'cached_parent_scorer_replays':0}
ARRAYS={};CHECKS=[];FILE_READS=[]
RESULT={'schema':'hepta.pocket4.six-forward-historical-diagnostic.v1','status':'STARTED','model_weight_edits':0,'optimizer_steps':0,'backward_calls':0,'broker_orders':0,'fresh_holdout':False,'promotion_authority':False,'measurements':[]}
def canonical(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(v):return hashlib.sha256(canonical(v)).hexdigest()
def need(ok,reason):
    if not ok:raise RuntimeError(reason)
def write_json(path,value):
    with path.open('xb') as f:f.write(canonical(value)+b'\n');f.flush();os.fsync(f.fileno())
def identity(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)
def read_bound(desc,retain=True):
    path=Path(desc['path']);before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,'REGULAR_SINGLE_LINK_INPUT:'+str(path))
    need(before.st_size==desc['bytes'],'INPUT_SIZE_CHANGED:'+str(path))
    h=hashlib.sha256();parts=[]
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
        need(identity(os.fstat(f.fileno()))==identity(before),'INPUT_OPEN_RACE')
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
            if retain:parts.append(block)
        need(identity(os.fstat(f.fileno()))==identity(before),'INPUT_READ_RACE')
    need(identity(path.lstat())==identity(before),'INPUT_PATH_RACE')
    need(h.hexdigest()==desc['sha256'],'INPUT_HASH_CHANGED:'+str(path))
    FILE_READS.append({'path':str(path),'bytes':before.st_size,'sha256':h.hexdigest(),'stat_identity':list(identity(before))})
    return b''.join(parts) if retain else None
def load_json(desc):
    need(desc['bytes']<=4*1024*1024,'JSON_BYTE_CAP')
    return json.loads(read_bound(desc))
def phase(name):print(json.dumps({'phase':name,'seconds':time.monotonic()-START,'counts':COUNTS}),flush=True)
def compare(name,actual,expected,atol,rtol):
    need(len(actual)==len(expected),'COMPARISON_SHAPE:'+name)
    diffs=[abs(float(a)-float(b)) for a,b in zip(actual,expected)]
    passed=all(math.isfinite(float(a)) and d<=atol+rtol*abs(float(b)) for a,b,d in zip(actual,expected,diffs))
    row={'name':name,'passed':passed,'max_abs_error':max(diffs,default=0.0),'atol':atol,'rtol':rtol}
    CHECKS.append(row);return row
def run(protocol,out):
    global torch,np
    need(protocol['maximum_full_forwards']==6,'UNREVIEWED_FORWARD_BUDGET')
    resource.setrlimit(resource.RLIMIT_CPU,tuple(protocol['budget']['worker_cpu_seconds_soft_hard']))
    allowed_cpus=os.sched_getaffinity(0)
    need(bool(allowed_cpus),'EMPTY_CPU_AFFINITY')
    os.sched_setaffinity(0,{min(allowed_cpus)})
    os.umask(0o077)
    need(not (out/'RESULT.json').exists(),'EXISTING_RESULT')
    mem={}
    for line in Path('/proc/meminfo').read_text().splitlines():
        k,_,v=line.partition(':')
        if k in ('MemAvailable','MemTotal'):mem[k]=int(v.split()[0])*1024
    need(mem['MemAvailable']>=protocol['budget']['minimum_host_available_memory_bytes'],'HOST_MEMORY_PREFLIGHT')
    RESULT['memory_preflight']=mem
    cg_entries=[line.split(':',2) for line in Path('/proc/self/cgroup').read_text().splitlines()]
    unified=[row[2] for row in cg_entries if row[:2]==['0','']]
    need(len(unified)==1 and '..' not in Path(unified[0]).parts,'CGROUP_V2_REQUIRED')
    cg=Path('/sys/fs/cgroup')/unified[0].lstrip('/')
    memory_max=(cg/'memory.max').read_text().strip();cpu_max=(cg/'cpu.max').read_text().split()
    need(memory_max!='max' and int(memory_max)<=protocol['budget']['systemd_memory_max_bytes'],'MEMORYMAX_NOT_ENFORCED')
    need(cpu_max[0]!='max' and int(cpu_max[0])*100<=int(cpu_max[1])*protocol['budget']['cpu_quota_percent'],'CPUQUOTA_NOT_ENFORCED')
    RESULT['cgroup_enforcement']={'path':unified[0],'memory_max':memory_max,'cpu_max':cpu_max,'cpu_affinity':sorted(os.sched_getaffinity(0))}
    phase('READ_PINNED_INPUTS')
    jobs={k:load_json(v) for k,v in protocol['jobs'].items()}
    manifests={k:load_json(v['manifest']) for k,v in protocol['endpoints'].items()}
    current=jobs['current'];runtime=Path(current['runtime_directory'])
    need(str(runtime)==protocol['runtime_directory'],'RUNTIME_DIRECTORY_CHANGED')
    source_records=[]
    for relative,expected in sorted(current['runtime_sha256'].items()):
        if relative.startswith('learn/laya_cell/') and relative.endswith('.py'):
            p=runtime/relative;s=p.lstat()
            read_bound({'path':str(p),'bytes':s.st_size,'sha256':expected},False)
            source_records.append({'path':str(p),'bytes':s.st_size,'sha256':expected})
    for name in protocol['shared_math_modules']:
        key='learn/laya_cell/'+name
        need(all(j['runtime_sha256'][key]==current['runtime_sha256'][key] for j in jobs.values()),'HISTORICAL_MATH_SOURCE_MISMATCH:'+name)
    for desc in protocol['installed_code_files']:read_bound(desc,False)
    for key,e in protocol['endpoints'].items():
        m=manifests[key]
        need(m['candidate_id']==e['candidate_id'] and m['adapter_sha256']==e['adapter']['sha256'],'ENDPOINT_MANIFEST')
        need(m['base_id']==protocol['base_id'],'BASE_ID')
        read_bound(e['adapter'],False)
    parent=manifests['parent']
    need(digest({'base':parent['base_id'],'profile':parent['profile'],'adapter':'ZERO_DELTA'})==protocol['zero_delta_ancestor_id']==parent['parent_id'],'ZERO_DELTA_ANCESTRY')
    need(parent['candidate_id']!=protocol['zero_delta_ancestor_id'],'PARENT_IS_TRAINED_NOT_ZERO_DELTA')
    read_bound(protocol['base_checkpoint'],False);read_bound(protocol['tokenizer_file'],False)
    base_manifest=load_json(protocol['base_manifest'])
    inputs=[]
    for item in protocol['inputs']:
        pred=load_json(item['prediction']);committed=load_json(item['committed_input']);plan=load_json(item['plan'])
        need(pred['input_id']==item['input_id']==digest(pred['input']),'MODEL_INPUT_ID')
        need(pred['input']==committed['state'],'COMMITTED_MODEL_STATE')
        need(pred['input_receipt_sha256']==item['committed_input']['sha256'],'COMMITTED_INPUT_PIN')
        need(committed['sample']['targets']==[None,None] and committed['sample']['outcome_receipts']==[None,None],'MODEL_INPUT_ALREADY_LABELLED')
        need(pred['candidate_id']==manifests[item['historical_endpoint']]['candidate_id'] and pred['parent_id']==parent['candidate_id'],'SAVED_REFERENCE_ENDPOINT')
        need(plan['candidate_manifest_sha256']==protocol['endpoints'][item['historical_endpoint']]['manifest']['sha256'],'PLAN_CHECKPOINT_PIN')
        need(pred['price_input_profile']==pred['parent_price_input_profile']=='LEGACY_RAW_CAUSAL_QUOTES_V1','UNREVIEWED_INPUT_PROFILE')
        inputs.append((item,pred,committed,plan))
    phase('IMPORT_PINNED_CPU_RUNTIME')
    sys.dont_write_bytecode=True;sys.path.insert(0,str(runtime/'learn'))
    import torch
    import numpy as np
    import transformers
    import laya
    need(str(torch.__version__)==protocol['expected_versions']['torch'],'TORCH_VERSION')
    need(transformers.__version__==protocol['expected_versions']['transformers'],'TRANSFORMERS_VERSION')
    need(laya.__version__==protocol['expected_versions']['laya'],'LAYA_VERSION')
    need(platform.python_version()==protocol['expected_versions']['python'],'PYTHON_VERSION')
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.set_grad_enabled(False)
    from laya_cell.model import load_verified_laya
    from laya_cell.tokenizer import load_local_tokenizer
    from laya_cell.resident_model import ResidentDecisionCell
    from laya_cell.dataset import encode_rows,question
    from laya_cell.resident_price_calibration_v3 import apply as price_apply
    from laya_cell.resident_action_v2_research import v2_action_inference
    from safetensors.torch import load_file
    RESULT['runtime']={'python':platform.python_version(),'torch':str(torch.__version__),'transformers':transformers.__version__,'laya':laya.__version__,'numpy':np.__version__,'cpu_threads':torch.get_num_threads(),'cpu_interop_threads':torch.get_num_interop_threads(),'backend':'CPU_DIAGNOSTIC_USING_ORIGINAL_ENFORCE_GPU_FALSE_LOADER','same_as_saved_ROCM_backend':False,'matmul_precision':torch.get_float32_matmul_precision()}
    for item,pred,committed,plan in inputs:
        h=manifests[item['historical_endpoint']]
        need(h['price_calibration']==plan['price_calibration'],'CHILD_CALIBRATION_BINDING')
        compare(item['key']+'/saved_child_calibration_contract',price_apply(h['price_calibration'],pred['candidate_raw_probs']),pred['candidate_probs'],1e-12,0.0)
        compare(item['key']+'/saved_parent_calibration_contract',price_apply(plan['parent_calibration_comparator']['calibration'],pred['parent_probs']),pred['calibrated_parent_probs'],1e-12,0.0)
    phase('LOAD_ORIGINAL_FULL_BASE_ON_CPU')
    raw,tok,base_id=load_verified_laya(Path(protocol['base_directory']),base_manifest,enforce_gpu=False)
    # The CPU loader builds AutoTokenizer; prediction on Pocket4 uses this exact
    # original local-tokenizer implementation, which is used for every probe input.
    RESULT['cpu_loader_tokenizer_type']=type(tok).__name__
    del tok
    tok=load_local_tokenizer(Path(protocol['base_directory'])/'tokenizer')
    RESULT['actual_prediction_tokenizer_type']=type(tok).__name__
    need(len(tok)<=raw.encoder.get_input_embeddings().num_embeddings and max(tok.get_vocab().values())<raw.encoder.get_input_embeddings().num_embeddings,'ORIGINAL_TOKENIZER_EMBEDDING_CONTRACT')
    need(base_id==protocol['base_id'],'LOADED_BASE_ID')
    need(all(p.device.type=='cpu' and (not p.is_floating_point() or p.dtype==torch.float32) for p in raw.parameters()),'CPU_FP32_RUNTIME_REQUIRED')
    cell=ResidentDecisionCell(raw,base_id).eval();initial=cell.trainable_state();states={}
    for key,e in protocol['endpoints'].items():
        state=load_file(e['adapter']['path'],device='cpu')
        need(all(v.dtype==torch.float32 and torch.isfinite(v).all() for v in state.values()),'ADAPTER_FP32_FINITE')
        if key=='parent':
            need(set(state)=={n for n in initial if '.scorer.' in n},'PARENT_SCORER_ONLY_MASK')
            state={**{n:v.clone() for n,v in initial.items()},**state}
        need(set(state)==set(initial),'ENDPOINT_TENSOR_MASK')
        states[key]=state
    basis={}
    for name,module in [('ACT_final',cell.model.act_head[2]),('PRICE_final',cell.model.scorer[3])]:
        basis[name+'__base_weight']=module.base.weight.detach().cpu().numpy().copy()
        if module.base.bias is not None:basis[name+'__base_bias']=module.base.bias.detach().cpu().numpy().copy()
    for endpoint,state in states.items():
        for name,value in state.items():basis[endpoint+'__'+name]=value.detach().cpu().numpy().copy()
    with (out/'HEAD_BASIS_AND_ADAPTERS.private.npz').open('xb') as stream:
        np.savez_compressed(stream,**basis);stream.flush();os.fsync(stream.fileno())
    def encoder_counter(_m,_args):
        COUNTS['encoder_calls']+=1;need(COUNTS['encoder_calls']<=6,'ENCODER_CALL_BUDGET')
    encoder_hook=cell.model.encoder.register_forward_pre_hook(encoder_counter);endpoint_records=[]
    def full_forward(item,key,batch):
        need(COUNTS['full_forward_attempts']<6,'FULL_FORWARD_BUDGET')
        cell.restore_trainable(states[key]);captured={};handles=[]
        def capture(name):
            def f(_m,args):
                need(name not in captured,'REPEATED_FEATURE_CAPTURE:'+name);captured[name]=args[0].detach().clone()
            return f
        for name,module in [('price_marker768',cell.model.scorer),('price_last_hidden768',cell.model.scorer[3]),('act_input772',cell.model.act_head[0]),('act_hidden256',cell.model.act_head[2])]:
            handles.append(module.register_forward_pre_hook(capture(name)))
        COUNTS['full_forward_attempts']+=1;phase('FORWARD_'+item['key']+'_'+key);t=time.monotonic()
        try:
            with torch.inference_mode():p,a=cell(**batch)
        finally:
            for handle in handles:handle.remove()
        COUNTS['full_forward_completed']+=1
        need(p.shape==(1,7) and a.shape==(1,2) and p.dtype==a.dtype==torch.float32,'LOGIT_SHAPES')
        for name,shape in {'price_marker768':(1,7,768),'price_last_hidden768':(1,7,768),'act_input772':(1,772),'act_hidden256':(1,256)}.items():
            need(captured[name].shape==shape and captured[name].dtype==torch.float32 and torch.isfinite(captured[name]).all(),'ACTUAL_FEATURE_SHAPE:'+name)
        need(torch.isfinite(p).all() and torch.isfinite(a).all(),'NONFINITE_MODEL_OUTPUT')
        with torch.inference_mode():
            pp=cell.model.scorer[3](captured['price_last_hidden768']).squeeze(-1).float().masked_fill(~batch['marker_mask'],-1e4)
            aa=cell.model.act_head[2](captured['act_hidden256'])
        COUNTS['last_price_layer_replays']+=1;COUNTS['last_act_layer_replays']+=1
        CHECKS.append({'name':item['key']+'/'+key+'/original_unmerged_PRICE_last_layer_exact','passed':bool(torch.equal(pp,p))})
        CHECKS.append({'name':item['key']+'/'+key+'/original_unmerged_ACT_last_layer_exact','passed':bool(torch.equal(aa,a))})
        prefix=item['key']+'__'+key+'__'
        for name,value in {**captured,'price_logits':p,'act_logits':a}.items():ARRAYS[prefix+name]=value.detach().cpu().contiguous().numpy().copy()
        # Preserve each actual completed capture before later endpoints or gates.
        with (out/('CAPTURE__'+item['key']+'__'+key+'.private.npz')).open('xb') as stream:
            np.savez_compressed(stream,**{k:v for k,v in ARRAYS.items() if k.startswith(prefix)})
            stream.flush();os.fsync(stream.fileno())
        entry={'input_key':item['key'],'endpoint':key,'candidate_id':protocol['endpoints'][key]['candidate_id'],'adapter_sha256':protocol['endpoints'][key]['adapter']['sha256'],'raw_price_probs':p.softmax(-1)[0].cpu().tolist(),'raw_act_softmax':a.softmax(-1)[0].cpu().tolist(),'forward_wall_seconds':time.monotonic()-t,'saved_current_reference_available':False}
        if key!='parent':
            m=manifests[key];entry['price_probs']=price_apply(m['price_calibration'],entry['raw_price_probs'])
            report=v2_action_inference(a,m['action_training_profile'])
            value=report['action_correct_probs'][0] if report['action_correct_probs'] is not None else None
            entry.update(action_inference=report,act_escalate_probs=([value,1-value] if value is not None else None),price_model_weight=m['price_calibration']['model_weight'])
        endpoint_records.append(entry)
        return entry,captured,p,a
    try:
        for item,pred,committed,plan in inputs:
            batch=encode_rows(tok,[{'state':pred['input'],'question':question(pred['horizon_sec'])}])
            need(all(v.device.type=='cpu' for v in batch.values()),'CPU_INPUTS_ONLY')
            need(batch['marker_mask'].sum().item()==7 and batch['input_ids'].shape[1]<=1024,'TOKEN_MARKER_CONTRACT')
            for name,value in batch.items():ARRAYS[item['key']+'__tokens__'+name]=value.cpu().numpy().copy()
            pr,pc,pp,pa=full_forward(item,'parent',batch)
            hr,hc,hp,ha=full_forward(item,item['historical_endpoint'],batch)
            cr,cc,cp,ca=full_forward(item,'current',batch)
            at,rt=protocol['probability_tolerance']['atol'],protocol['probability_tolerance']['rtol']
            compare(item['key']+'/parent_raw_saved_ROCM',pr['raw_price_probs'],pred['parent_probs'],at,rt)
            compare(item['key']+'/parent_calibrated_saved_ROCM',price_apply(plan['parent_calibration_comparator']['calibration'],pr['raw_price_probs']),pred['calibrated_parent_probs'],at,rt)
            compare(item['key']+'/historical_child_raw_saved_ROCM',hr['raw_price_probs'],pred['candidate_raw_probs'],at,rt)
            compare(item['key']+'/historical_child_calibrated_saved_ROCM',hr['price_probs'],pred['candidate_probs'],at,rt)
            if hr['act_escalate_probs'] is None or pred['candidate_act_escalate_probs'] is None:
                CHECKS.append({'name':item['key']+'/historical_ACT_abstention','passed':hr['act_escalate_probs']==pred['candidate_act_escalate_probs']})
            else:compare(item['key']+'/historical_ACT_saved_ROCM',hr['act_escalate_probs'],pred['candidate_act_escalate_probs'],at,rt)
            for field in ('status','recommendations','ood_abstentions','frozen_profile_id'):
                CHECKS.append({'name':item['key']+'/historical_ACT_'+field,'passed':hr['action_inference'].get(field)==pred['action_inference'].get(field)})
            for key,cap in [('historical',hc),('current',cc)]:
                CHECKS.append({'name':item['key']+'/'+key+'/frozen_marker_representation_exact','passed':bool(torch.equal(pc['price_marker768'],cap['price_marker768']))})
                CHECKS.append({'name':item['key']+'/'+key+'/frozen_pooled_prefix_exact','passed':bool(torch.equal(pc['act_input772'][:,:768],cap['act_input772'][:,:768]))})
            cell.restore_trainable(states['parent'])
            with torch.inference_mode():cached_p=cell.model.scorer(hc['price_marker768']).squeeze(-1).float().masked_fill(~batch['marker_mask'],-1e4)
            COUNTS['cached_parent_scorer_replays']+=1
            CHECKS.append({'name':item['key']+'/saved_cached_parent_path_vs_full_parent_exact','passed':bool(torch.equal(cached_p,pp))})
            RESULT['measurements'].append({'input_key':item['key'],'current_vs_parent_ACT_hidden_max_abs':float((cc['act_hidden256']-pc['act_hidden256']).abs().max()),'current_vs_parent_PRICE_last_hidden_max_abs':float((cc['price_last_hidden768']-pc['price_last_hidden768']).abs().max()),'current_vs_parent_confidence4_max_abs':float((cc['act_input772'][:,768:]-pc['act_input772'][:,768:]).abs().max())})
    finally:encoder_hook.remove()
    phase('VERIFY_UNCHANGED_BASE_AND_IMPORTED_SOURCE');cell.assert_frozen()
    need(all(p.grad is None for p in cell.parameters()),'UNEXPECTED_GRADIENT')
    need(not torch.cuda.is_initialized(),'GPU_INITIALIZATION_FORBIDDEN_FOR_CPU_PROBE')
    for desc in source_records:read_bound(desc,False)
    for desc in protocol['installed_code_files']:read_bound(desc,False)
    for e in protocol['endpoints'].values():read_bound(e['adapter'],False)
    read_bound(protocol['base_checkpoint'],False)
    need(COUNTS['full_forward_completed']==COUNTS['encoder_calls']==6,'FORWARD_COUNT')
    RESULT.update(endpoint_results=endpoint_records,passed=all(x['passed'] for x in CHECKS),quality_improvement_measured=False,current_child_has_no_saved_reference_on_these_rows=True)
    RESULT['status']='PASSED_HISTORICAL_RECONSTRUCTION' if RESULT['passed'] else 'RECONSTRUCTION_GATE_FAILED'
    path=out/'REAL_ACTIVATIONS.private.npz';np.savez_compressed(path,**ARRAYS)
    need(path.stat().st_size<=8*1024*1024,'ACTIVATION_OUTPUT_CAP')
    RESULT['activation_file']={'name':path.name,'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'array_count':len(ARRAYS),'arrays':{k:{'shape':list(v.shape),'dtype':str(v.dtype),'raw_sha256':hashlib.sha256(v.tobytes(order='C')).hexdigest()} for k,v in ARRAYS.items()}}
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True);parser.add_argument('--protocol-sha256',required=True);parser.add_argument('--output',required=True);args=parser.parse_args()
    b=Path(args.protocol).read_bytes();need(hashlib.sha256(b).hexdigest()==args.protocol_sha256,'FROZEN_PROTOCOL_HASH')
    protocol=json.loads(b);out=Path(args.output);out.mkdir(mode=0o700,parents=False,exist_ok=False)
    RESULT['protocol_sha256']=args.protocol_sha256
    try:run(protocol,out)
    except BaseException as exc:RESULT.update(status='FAILED_CLOSED',passed=False,error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
    finally:
        RESULT['counts']=dict(COUNTS);RESULT['checks']=CHECKS;RESULT['elapsed_wall_seconds']=time.monotonic()-START
        u=resource.getrusage(resource.RUSAGE_SELF);RESULT['resource_usage']={'user_cpu_seconds':u.ru_utime,'system_cpu_seconds':u.ru_stime,'maxrss_bytes':u.ru_maxrss*1024};RESULT['bound_file_reads']=FILE_READS
        write_json(out/'RESULT.json',RESULT)
        print(json.dumps({'status':RESULT['status'],'passed':RESULT.get('passed',False),'counts':COUNTS,'wall_seconds':RESULT['elapsed_wall_seconds']}),flush=True)
    return 0 if RESULT.get('passed') else 1
if __name__=='__main__':raise SystemExit(main())
