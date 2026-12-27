"""One frozen three-endpoint Theta replay. Local inputs only; never downloads."""
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback
sys.dont_write_bytecode=True

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def put(path,value):
    with Path(path).open('x',encoding='utf-8') as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n');f.flush();os.fsync(f.fileno())

def read_pinned(path,expected):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or sha(path)!=expected:raise ValueError('pinned file identity: '+str(path))
    return json.loads(path.read_text())

def contained(root,name):
    p=Path(name)
    if p.is_absolute() or '..' in p.parts:raise ValueError('relative path required')
    p=Path(root)/p
    if p.is_symlink() or not p.resolve().is_relative_to(Path(root).resolve()):raise ValueError('path escape')
    return p

def memory_available():
    rows=dict(line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())
    return int(rows['MemAvailable'].split()[0])*1024

def cgroup_gate(protocol):
    relative=[x.split(':',2)[2] for x in Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::')]
    if len(relative)!=1:raise ValueError('cgroup v2 required')
    path=Path('/sys/fs/cgroup')/relative[0].lstrip('/')
    values={n:(path/n).read_text().strip() for n in ['memory.max','memory.swap.max','pids.max','cpu.max']}
    if int(values['memory.max'])!=protocol['cgroup_memory_max_bytes'] or values['memory.swap.max']!='0' or int(values['pids.max'])!=64:raise ValueError('scientific memory/task cgroup mismatch')
    q,p=values['cpu.max'].split()
    if q=='max' or int(q)>2*int(p):raise ValueError('scientific CPU quota exceeds two cores')
    raw=subprocess.run(['/usr/bin/systemctl','--user','show',protocol['unit'],'--property=RuntimeMaxUSec,TimeoutStopUSec,KillMode'],capture_output=True,text=True,timeout=10,check=True).stdout
    props=dict(line.split('=',1) for line in raw.splitlines() if '=' in line)
    if props.get('RuntimeMaxUSec') not in {'40min','2400s','2400000000us'} or props.get('TimeoutStopUSec') not in {'5s','5000000us'} or props.get('KillMode')!='control-group':raise ValueError('scientific wall/whole-cgroup mismatch')
    return {'path':str(path),'raw_values':values,'unit_show':raw}

def tensor_state_hash(module):
    h=hashlib.sha256()
    for name,tensor in sorted(module.state_dict().items()):
        h.update(json.dumps({'name':name,'shape':list(tensor.shape),'dtype':str(tensor.dtype)},sort_keys=True,separators=(',',':')).encode()+b'\0')
        h.update(tensor.detach().reshape(-1).contiguous().view(torch.uint8).cpu().numpy().tobytes())
    return h.hexdigest()

class IndexedDataset:
    def __init__(self,dataset):self.dataset=dataset
    def __len__(self):return len(self.dataset)
    def __getitem__(self,index):
        image,label=self.dataset[index]
        return image,label,index

class Journal:
    def __init__(self,path):
        self.file=Path(path).open('x',encoding='utf-8');self.counters={};self.phase='preflight';self.window=None;self.step=None
    def event(self,name,**fields):
        row={'event':name,'phase':self.phase,'window':self.window,'step':self.step,'monotonic':time.monotonic(),**fields}
        self.file.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n');self.file.flush();os.fsync(self.file.fileno())
    def inc(self,name):
        self.counters[name]=self.counters.get(name,0)+1;self.event(name,count=self.counters[name])
    def hook(self,name,module):
        before=module.register_forward_pre_hook(lambda _m,_a:self.inc(name+'_forward_started'))
        after=module.register_forward_hook(lambda _m,_a,_o:self.inc(name+'_forward_returned'))
        return before,after

def freeze_checkpoint(path,state,reference):
    if set(state)!=set(reference):raise ValueError('decoded keys differ')
    tensors={}
    for name,value in state.items():
        original=reference[name]
        if value.shape!=original.shape or value.dtype!=torch.float32 or not torch.isfinite(value).all().item():raise ValueError('invalid decoded F32 endpoint')
        tensors[name]=value.detach().cpu().contiguous()
    safetensors_save(tensors,str(path))
    with Path(path).open('rb') as f:os.fsync(f.fileno())
    return {'path':Path(path).name,'bytes':Path(path).stat().st_size,'sha256':sha(path)}

def evaluate(name,network,dataset,out,journal,device):
    journal.phase='task_'+name;journal.window=None;journal.step=None
    torch.cuda.synchronize();started=time.monotonic()
    network=network.to(device).eval();network.requires_grad_(False)
    loader_kwargs={'batch_size':256,'num_workers':0,'shuffle':False,'drop_last':False,'persistent_workers':False,'generator':torch.Generator().manual_seed(0)}
    if loader_kwargs['num_workers']>0:loader_kwargs['multiprocessing_context']='spawn'
    loader=DataLoader(IndexedDataset(dataset),**loader_kwargs)
    scores=[];labels=[];indices=[];batches=0
    with torch.inference_mode():
        for images,y,index in loader:
            journal.inc('task_batches_started')
            logits=network(images.to(device))
            if logits.dtype!=torch.float32 or logits.shape!=(len(y),10) or not torch.isfinite(logits).all().item():raise ValueError('invalid task logits')
            scores.append(logits.cpu());labels.append(y);indices.append(index);batches+=1
            journal.counters['task_examples_returned']=journal.counters.get('task_examples_returned',0)+len(y)
            journal.inc('task_batches_returned')
    torch.cuda.synchronize();elapsed=time.monotonic()-started
    logits=torch.cat(scores);y=torch.cat(labels);index=torch.cat(indices)
    if len(y)!=10000 or batches!=40 or not torch.equal(index,torch.arange(10000)):raise ValueError('test cardinality/order changed')
    pred=logits.argmax(1);correct=int((pred==y).sum().item())
    path=out/(name+'.per_example.safetensors')
    safetensors_save({'logits':logits.contiguous(),'labels':y.contiguous(),'predictions':pred.contiguous(),'indices':index.contiguous()},str(path))
    network.to('cpu')
    row={'name':name,'examples':10000,'batches':batches,'correct':correct,'top1_percent':correct/100,'labels_sha256':hashlib.sha256(y.numpy().tobytes()).hexdigest(),'indices_sha256':hashlib.sha256(index.numpy().tobytes()).hexdigest(),'evaluation_wall_seconds':elapsed,'per_example_file':{'path':path.name,'bytes':path.stat().st_size,'sha256':sha(path)}}
    put(out/(name+'.EVALUATION.json'),row)
    return row

def refine_latents(pipeline,encoded,windows,out,journal,device):
    refined=[];trace=out/'LATENT_TEN_STEP_TRACE.jsonl'
    with trace.open('x',encoding='utf-8') as log:
        for index,window in enumerate(windows):
            journal.phase='latent_refinement';journal.window=index
            tokens=torch.stack([window.tokens]).float()
            mask=torch.stack([window.mask]);positions=torch.stack([window.pos])
            signals={name:torch.stack([window.signals[name]]) for name in window.signals}
            denominator=((tokens**2)*mask).sum((1,2))
            if tokens.device.type!='cpu' or not torch.isfinite(denominator).all().item() or not (denominator>0).all().item():raise ValueError('invalid original masked denominator; no epsilon repair')
            z=torch.stack([encoded.latents[index].float()]).to(device).requires_grad_()
            optimizer=torch.optim.Adam([z],lr=0.05)
            journal.inc('latent_optimizers_created')
            if len(optimizer.param_groups)!=1 or len(optimizer.param_groups[0]['params'])!=1 or optimizer.param_groups[0]['params'][0] is not z:raise ValueError('optimizer scope')
            for step in range(10):
                journal.step=step;torch.cuda.synchronize();started=time.monotonic()
                decoded=pipeline.model.decode(z,positions,signals=signals,batch_size=1)
                if decoded.device.type!='cpu' or decoded.dtype!=torch.float32 or decoded.shape!=tokens.shape or not decoded.requires_grad:raise ValueError('official CPU differentiable decoder path changed')
                errors=((decoded-tokens)**2*mask).sum((1,2))/((tokens**2)*mask).sum((1,2))
                loss=errors.sum()
                if not torch.isfinite(loss).item():raise ValueError('non-finite original objective')
                optimizer.zero_grad()
                journal.inc('latent_backward_started');loss.backward();journal.inc('latent_backward_returned')
                if z.grad is None or not torch.isfinite(z.grad).all().item():raise ValueError('invalid latent gradient')
                gradient_l2=float(z.grad.detach().double().norm().item())
                journal.inc('latent_adam_step_started');optimizer.step();journal.inc('latent_adam_step_returned')
                if not torch.isfinite(z).all().item():raise ValueError('non-finite final step latent')
                torch.cuda.synchronize()
                row={'window':index,'step':step+1,'pre_step_masked_relative_squared_error':float(errors[0].detach().item()),'gradient_l2':gradient_l2,'post_step_latent_l2':float(z.detach().double().norm().item()),'wall_seconds':time.monotonic()-started,'loss_device':'cpu','latent_device':str(z.device),'lr':0.05}
                log.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n');log.flush();os.fsync(log.fileno())
            if any(p.requires_grad or p.grad is not None for p in pipeline.model.parameters()):raise ValueError('Theta parameters received gradients')
            refined.extend(z.detach().cpu().unbind(0))
    journal.window=None;journal.step=None
    return EncodedModel(latents=refined,state_dict=encoded.state_dict)

def verify_assets(task,assets):
    rows=[]
    for expected in assets['files']:
        p=contained(task,expected['path']);before=p.stat()
        if not p.is_file() or before.st_size!=expected['bytes']:raise ValueError('input extent changed')
        actual=sha(p);after=p.stat()
        if actual!=expected['sha256'] or any(getattr(before,k)!=getattr(after,k) for k in ['st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns']):raise ValueError('full input identity changed')
        rows.append({'path':expected['path'],'bytes':before.st_size,'sha256':actual})
    return rows

def weight_error(state,reference):
    numerator=0.0;denominator=0.0;maximum=0.0;count=0
    for name,original in reference.items():
        x=state[name].detach().cpu().double();r=original.detach().cpu().double()
        d=x-r;numerator+=float((d*d).sum().item());denominator+=float((r*r).sum().item())
        maximum=max(maximum,float(d.abs().max().item()));count+=r.numel()
    if not denominator>0 or not all(math.isfinite(x) for x in [numerator,denominator,maximum]):raise ValueError('invalid global weight metric')
    return {'numel':count,'squared_l2_error':numerator,'reference_squared_l2':denominator,'relative_squared_l2':numerator/denominator,'maximum_abs_error':maximum,'arithmetic':'CPU F64 reductions; descriptive, not exact-rational'}

def scientific_run(task,protocol,assets,environment,out,journal,result):
    global torch,DataLoader,EncodedModel,safetensors_save,safetensors_load
    for name,version in environment['versions'].items():
        if importlib.metadata.version(name)!=version:raise ValueError('runtime package version drift: '+name)
    if sha(Path(sys.executable).resolve())!=environment['task_executable_sha256']:raise ValueError('interpreter identity drift')
    for row in protocol['official_source_files']:
        p=contained(task,row['path'])
        if p.stat().st_size!=row['bytes'] or sha(p)!=row['sha256']:raise ValueError('official source drift')
    if memory_available()<protocol['host_mem_available_floor_bytes']:raise ValueError('host MemAvailable floor; UMA address limit is not free RAM')
    sys.path.insert(0,str(task/'official/src'))
    import copy
    import torch
    import timm
    import torchvision
    import theta
    from theta import WeightSpacePipeline,EncodedModel
    from torch.utils.data import DataLoader
    from safetensors.torch import save_file as safetensors_save,load_file as safetensors_load
    if not Path(theta.__file__).resolve().is_relative_to((task/'official/src').resolve()):raise ValueError('wrong Theta package')
    if torch.__version__!=protocol['torch_version'] or torch.version.hip!=protocol['hip_version'] or not torch.cuda.is_available():raise ValueError('frozen GPU runtime unavailable')
    device=torch.device('cuda:0');props=torch.cuda.get_device_properties(device)
    if props.name!=protocol['device_name']:raise ValueError('different GPU')
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.manual_seed(0)
    torch.set_default_dtype(torch.float32);torch.set_float32_matmul_precision('highest')
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    torch.cuda.set_per_process_memory_fraction(protocol['pytorch_allocator_cap_bytes']/props.total_memory,device)
    torch.cuda.reset_peak_memory_stats(device)
    result['numeric_profile']={'python':sys.version,'torch':torch.__version__,'hip':torch.version.hip,'cuda_version':torch.version.cuda,'device_name':props.name,'driver_reported_address_budget_bytes':props.total_memory,'driver_budget_is_not_host_free_ram':True,'host_mem_available_at_load':memory_available(),'float32_matmul_precision':torch.get_float32_matmul_precision(),'amp':False,'tf32':False,'torch_threads':torch.get_num_threads(),'deterministic_algorithms':torch.are_deterministic_algorithms_enabled(),'flash_sdp_enabled':torch.backends.cuda.flash_sdp_enabled(),'mem_efficient_sdp_enabled':torch.backends.cuda.mem_efficient_sdp_enabled(),'math_sdp_enabled':torch.backends.cuda.math_sdp_enabled(),'pytorch_allocator_cap_bytes':protocol['pytorch_allocator_cap_bytes'],'allocator_cap_scope':'PyTorch allocator only; other driver allocations are not covered by this claim'}
    put(out/'NUMERIC_PROFILE_BEFORE_MODEL.json',result['numeric_profile'])
    pipeline=None;original=None;handles=[]
    try:
        journal.phase='construct_original';journal.inc('target_model_constructors_started')
        original=timm.create_model('vit_small_patch16_224',img_size=32,patch_size=4,num_classes=10)
        journal.inc('target_model_constructors_returned')
        target_state=safetensors_load(str(task/'assets/target/epoch_100.safetensors'),device='cpu')
        original.load_state_dict(target_state,strict=True);original.eval().requires_grad_(False)
        reference=original.state_dict()
        if len(reference)!=assets['target_header']['tensor_count'] or any(v.dtype!=torch.float32 or not torch.isfinite(v).all().item() for v in reference.values()):raise ValueError('target actual state contract')
        result['target_memory_before_sha256']=tensor_state_hash(original)
        journal.inc('target_deepcopies_started');reconstruction=copy.deepcopy(original);journal.inc('target_deepcopies_returned')
        handles.extend(journal.hook('task',original));handles.extend(journal.hook('task',reconstruction))
        transform=torchvision.transforms.Compose([torchvision.transforms.ToTensor(),torchvision.transforms.Normalize((0.4914,0.4822,0.4465),(0.2470,0.2435,0.2616))])
        dataset=torchvision.datasets.CIFAR10(str(task/'assets/cifar10'),train=False,download=False,transform=transform)
        if len(dataset)!=10000:raise ValueError('CIFAR test set size')
        result['evaluations']=[evaluate('original',original,dataset,out,journal,device)]
        journal.phase='load_theta';journal.inc('theta_loads_started')
        pipeline=WeightSpacePipeline.from_pretrained(str(task/'assets/theta'),local_files_only=True,torch_dtype=torch.float32,use_amp=False,trust_remote_code=False).to(device)
        pipeline.model.eval().requires_grad_(False);journal.inc('theta_loads_returned')
        if pipeline.config['use_amp'] or any(p.dtype!=torch.float32 or p.requires_grad for p in pipeline.model.parameters()):raise ValueError('Theta dtype/freeze mismatch')
        result['theta_memory_before_sha256']=tensor_state_hash(pipeline.model)
        handles.extend(journal.hook('theta_encoder',pipeline.model.autoencoder.encoder));handles.extend(journal.hook('theta_decoder',pipeline.model.autoencoder.decoder))
        journal.phase='theta_encode';torch.cuda.synchronize();started=time.monotonic()
        encoded=pipeline.encode(original,batch_size=1)
        torch.cuda.synchronize();result['encoding_wall_seconds']=time.monotonic()-started
        windows=pipeline.prepare_state(encoded.state_dict)
        if len(windows)!=assets['expected_windows'] or len(encoded.latents)!=len(windows):raise ValueError('frozen window count changed')
        if sum(int(w.mask.sum().item()) for w in windows)!=assets['target_numel']:raise ValueError('token-mask coverage')
        result['windows']=len(windows)
        return complete_endpoints(pipeline,original,reconstruction,reference,dataset,encoded,windows,out,journal,device,result)
    finally:
        for handle in handles:handle.remove()
        if pipeline is not None:
            result['theta_gradients_none']=all(p.grad is None and not p.requires_grad for p in pipeline.model.parameters())
            result['theta_memory_after_sha256']=tensor_state_hash(pipeline.model)
            if result.get('theta_memory_before_sha256') and result['theta_memory_after_sha256']!=result['theta_memory_before_sha256']:raise ValueError('Theta memory weights changed')
        if original is not None:
            result['target_memory_after_sha256']=tensor_state_hash(original)
            if result.get('target_memory_before_sha256') and result['target_memory_after_sha256']!=result['target_memory_before_sha256']:raise ValueError('original target memory weights changed')
        result['gpu_peak_allocated_bytes']=torch.cuda.max_memory_allocated(device)
        result['gpu_peak_reserved_bytes']=torch.cuda.max_memory_reserved(device)

def complete_endpoints(pipeline,original,reconstruction,reference,dataset,encoded,windows,out,journal,device,result):
    journal.phase='theta_decode_baseline';torch.cuda.synchronize();started=time.monotonic()
    baseline=pipeline.decode(encoded,batch_size=1)
    torch.cuda.synchronize();result['baseline_decode_wall_seconds']=time.monotonic()-started
    baseline_pin=freeze_checkpoint(out/'decoded_baseline.safetensors',baseline.state_dict,reference)
    baseline_pin['weight_error']=weight_error(baseline.state_dict,reference)
    put(out/'BASELINE_ENDPOINT_FROZEN.json',baseline_pin)
    reconstruction.load_state_dict(baseline.state_dict,strict=True)
    result['evaluations'].append(evaluate('decoded_baseline',reconstruction,dataset,out,journal,device))
    del baseline
    started=time.monotonic()
    refined=refine_latents(pipeline,encoded,windows,out,journal,device)
    result['latent_refinement_wall_seconds']=time.monotonic()-started
    journal.phase='theta_decode_fixed_final';torch.cuda.synchronize();started=time.monotonic()
    decoded=pipeline.decode(refined,batch_size=1)
    torch.cuda.synchronize();result['final_decode_wall_seconds']=time.monotonic()-started
    refined_pin=freeze_checkpoint(out/'latent_adam_step10.safetensors',decoded.state_dict,reference)
    refined_pin['weight_error']=weight_error(decoded.state_dict,reference)
    put(out/'REFINED_STEP10_ENDPOINT_FROZEN.json',refined_pin)
    reconstruction.load_state_dict(decoded.state_dict,strict=True)
    result['evaluations'].append(evaluate('latent_adam_step10',reconstruction,dataset,out,journal,device))
    if len({r['labels_sha256'] for r in result['evaluations']})!=1 or len({r['indices_sha256'] for r in result['evaluations']})!=1:raise ValueError('three-arm examples differ')
    w=len(windows)
    expected={'theta_encoder_forward_started':w,'theta_encoder_forward_returned':w,'theta_decoder_forward_started':12*w,'theta_decoder_forward_returned':12*w,'latent_backward_started':10*w,'latent_backward_returned':10*w,'latent_adam_step_started':10*w,'latent_adam_step_returned':10*w,'latent_optimizers_created':w,'task_forward_started':120,'task_forward_returned':120,'task_batches_started':120,'task_batches_returned':120,'task_examples_returned':30000,'target_model_constructors_started':1,'target_model_constructors_returned':1,'target_deepcopies_started':1,'target_deepcopies_returned':1,'theta_loads_started':1,'theta_loads_returned':1}
    for key,value in expected.items():
        if journal.counters.get(key)!=value:raise ValueError('counter mismatch: '+key)
    result.update(expected_counters=expected,baseline_endpoint=baseline_pin,refined_endpoint=refined_pin,endpoint_selection='fixed final step 10 for every window; no outcome-based selection',gradient_scope='latent Adam with frozen Theta weights; not gradient-free',direct_vs_traditional_training_control_in_this_replay=False)
    result['refined_minus_baseline_correct']=result['evaluations'][2]['correct']-result['evaluations'][1]['correct']
    result['refined_minus_original_correct']=result['evaluations'][2]['correct']-result['evaluations'][0]['correct']
    return True

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True);parser.add_argument('--protocol-sha256',required=True);args=parser.parse_args()
    protocol=read_pinned(args.protocol,args.protocol_sha256)
    if protocol['status']!='FROZEN_SCIENCE' or protocol['worker_sha256']!=sha(__file__):raise ValueError('unfrozen scientific source')
    task=Path(protocol['task_root']).resolve();out=task/'scientific_run_v2'
    if str(task)!='/home/qq/.local/state/hepta-research/wsp601614-theta200m-20261218-v1' or out.exists():raise ValueError('task/run identity')
    gate=cgroup_gate(protocol)
    resource.setrlimit(resource.RLIMIT_CPU,(1800,1810))
    out.mkdir(mode=0o700)
    for key in ['HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','HF_DATASETS_OFFLINE','HF_HUB_DISABLE_IMPLICIT_TOKEN']:os.environ[key]='1'
    os.environ['HF_HOME']=str(out/'offline_hf_cache')
    os.environ['PYTHONDONTWRITEBYTECODE']='1';os.environ['OMP_NUM_THREADS']='1';os.environ['MKL_NUM_THREADS']='1';os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['NUMEXPR_NUM_THREADS']='1'
    os.environ['TOKENIZERS_PARALLELISM']='false'
    put(out/'SCIENCE_LAUNCH_INTENT.json',{'protocol_sha256':args.protocol_sha256,'worker_sha256':sha(__file__),'utc_unix_seconds':time.time(),'fixed_test_evaluations':3,'fixed_test_examples':30000})
    result={'schema':'hepta.theta200m.three-arm-actual-result.v2','execution_passed':False,'protocol_sha256':args.protocol_sha256,'quality_improvement_assumed':False,'cgroup_gate':gate,'network_contract':'HF offline flags; local-only model path and torchvision download=False; no OS network-isolation claim'}
    journal=Journal(out/'EXECUTION_EVENTS.jsonl');started=time.monotonic();cpu=time.process_time();assets=None
    try:
        assets=read_pinned(task/'ASSETS_QUALIFIED.json',protocol['assets_qualified_sha256'])
        environment=read_pinned(task/'ENVIRONMENT_QUALIFIED.json',protocol['environment_qualified_sha256'])
        if not assets['passed']:raise ValueError('asset qualification failed')
        before=verify_assets(task,assets);put(out/'ALL_INPUTS_BEFORE.json',before)
        result['execution_passed']=scientific_run(task,protocol,assets,environment,out,journal,result)
    except BaseException as exc:
        result.update(execution_passed=False,error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
    finally:
        if assets is not None:
            try:put(out/'ALL_INPUTS_AFTER.json',verify_assets(task,assets));result['all_input_full_hashes_unchanged']=True
            except BaseException as exc:result.update(execution_passed=False,all_input_full_hashes_unchanged=False,input_postcheck_error=str(exc))
        cg=Path(gate['path'])
        result.update(counters=journal.counters,main_process_cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,main_process_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,host_mem_available_after=memory_available(),cgroup_cpu_stat=(cg/'cpu.stat').read_text(),cgroup_memory_peak=(cg/'memory.peak').read_text().strip())
        journal.event('worker_completed',execution_passed=result['execution_passed']);journal.file.close()
        put(out/'RESULT.json',result);print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    return 0 if result['execution_passed'] else 1

if __name__=='__main__':sys.exit(main())
