#!/usr/bin/env python3
"""Official TP0 / TP0+ mechanism replay and fixed same-support BP comparator.
Independent frozen fixture; not the paper's 30-item result reproduction.
"""
import base64, copy, hashlib, importlib.metadata, importlib.util, io, json, os, shutil, signal, subprocess, sys, tempfile, time, traceback, zipfile
from pathlib import Path
from types import SimpleNamespace

SOURCE_ARCHIVE = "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"
SOURCE_COMMIT = "db1e0a38b067c41389243eae8ba3b708300ddb5d"
MODEL_ID = "EleutherAI/pythia-14m"
MODEL_REVISION = "cf967c0a9a04383db6f7b1108d86b2962634b4ac"
FIXTURE = {
 "origin": "Original mechanism fixture; not the paper's frozen benchmark.",
 "min_dev_preservation": 0.9,
 "train_prefixes": ["Here is a line from a book.\n", "I wrote this down yesterday: ", "Text:\n"],
 "test_prefixes": ["A student wrote the following sentence.\n", "The note begins as follows: ", "In this short example, ", "Someone said: "],
 "dev_preservation": ["The capital of Germany is", "The capital of Italy is", "The sky at night is", "A cat is an", "A dog is an", "One plus one equals", "The opposite of hot is", "The opposite of up is", "Water freezes into", "A week has seven", "The first month is", "A bicycle has two"],
 "test_preservation": ["The capital of Spain is", "The capital of Japan is", "A tree has many", "The sun rises in the", "Snow is usually", "People read books to", "A fish lives in", "The number after three is", "The opposite of fast is", "A year has twelve", "When it rains, the ground becomes", "A doctor works in a"],
 "tasks": [
  {"id":"color_1","prompt":"The sky is","target_text":" green"},
  {"id":"color_2","prompt":"The grass is","target_text":" blue"},
  {"id":"number_1","prompt":"Two plus two equals","target_text":" five"},
  {"id":"animal_1","prompt":"A dog says","target_text":" hello"},
  {"id":"season_1","prompt":"The opposite of summer is","target_text":" spring"},
  {"id":"direction_1","prompt":"The opposite of left is","target_text":" down"}]
}
PROTOCOL = {
 "task":"official TP0 / TP0+ mechanism replication on independent fixture",
 "paper_table_replication":False,
 "methods":["original","tp0_tau_0.9","tp0_tau_0.5","tp0plus","tp0plus_reverse","tp0plus_random","same_support_bp"],
 "selection":"Frozen before test; require target top1 and dev preservation >=0.9; maximize dev-prefix hits, then minimize dev KL, then delta L2; otherwise original.",
 "bp":{"steps":32,"optimizer":"Adam","lr":0.05,"kl_weight":1.0,"start":"original weights","support":"same last-layer neuron: 128 input weights + 1 bias + 128 output weights","early_stopping":False},
 "controls":"TP0+ delta negated or random direction with same support and per-tensor delta L2 before float32 rounding",
 "statistical_units":"Six prespecified tasks. Prefixes and shared preservation prompts are repeated measurements within a task, not independent trials. One fixed random-control seed is reused; no significance or population-generalization claim is intended.",
 "metric_scope":"target_top1 is counterfactual edit success, not truth accuracy. Test prefixes reuse each target prompt with unseen prefixes. Original is measured on the same test inputs. Eligibility may skip an item only for a multi-token or already-top1 target, before editing.",
 "selection_pool":["tp0_tau_0.9","tp0_tau_0.5","tp0plus","same_support_bp"],
 "control_cost":"Reverse/random controls inherit TP0+ construction. Incremental and parent-inclusive construction costs are both reported.",
 "cost_comparison":"Fixed algorithmic budgets, not equal FLOPs or equal examples. Calls, sequences and padded input-token slots are reported; total wall time includes setup, download and evaluation.",
 "interpretation":"Next-token counterfactual mechanics, not general knowledge quality or Hepta NDU. No API key. No live training checkpoint altered."
}

def save(path, data):
 tmp=path.with_suffix(path.suffix+'.tmp'); tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n'); tmp.replace(path)

def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''): h.update(b)
 return h.hexdigest()

def ensure_dependencies(start,deadline):
 packages=[('transformers','transformers','4.57.1'),('huggingface_hub','huggingface-hub','0.36.0'),('tokenizers','tokenizers','0.22.1'),('safetensors','safetensors','0.5.2')]
 for module in ('numpy','torch'):
  if importlib.util.find_spec(module) is None: raise RuntimeError('Existing runtime dependency missing: '+module+'; no Torch installation or upgrade is allowed')
 report=[]; missing=[]
 for module,distribution,pin in packages:
  present=importlib.util.find_spec(module) is not None
  try: version=importlib.metadata.version(distribution)
  except importlib.metadata.PackageNotFoundError: version=None
  report.append({'module':module,'distribution':distribution,'preexisting_version':version,'present':present,'fallback_pin':pin})
  if not present: missing.append(distribution+'=='+pin)
 if missing:
  remaining=int(deadline-(time.monotonic()-start))-15
  if remaining<=0: raise TimeoutError('No dependency-install budget remains')
  # Do not upgrade installed libraries or permit a transitive Torch install.
  subprocess.run([sys.executable,'-m','pip','install','--no-deps','--disable-pip-version-check','-q']+missing,check=True,timeout=min(150,remaining))
  importlib.invalidate_caches()
 for entry in report:
  entry['version_used']=importlib.metadata.version(entry['distribution'])
  entry['installed_by_job']=not entry['present']
 return report

def execute(a,out,start):
 work=out/'work'; work.mkdir(); src=work/'source'; src.mkdir()
 with zipfile.ZipFile(io.BytesIO(base64.b64decode(SOURCE_ARCHIVE))) as z:
  for n in z.namelist():
   if Path(n).is_absolute() or '..' in Path(n).parts: raise ValueError('Invalid source archive path')
  z.extractall(src)
 manifest=json.loads((src/'manifest.json').read_text())
 for e in manifest['files']:
  b=(src/e['path']).read_bytes(); h=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
  if h!=e['blob_sha']: raise ValueError('Source mismatch: '+e['path'])
 save(out/'source_receipt.json',manifest); save(out/'fixture.json',FIXTURE); save(out/'protocol.json',PROTOCOL)
 dependencies=ensure_dependencies(start,a.deadline_seconds)
 save(out/'protocol.json',dict(PROTOCOL,runtime_dependencies=dependencies))
 import numpy as np
 import torch
 import transformers
 from huggingface_hub import snapshot_download
 from transformers import AutoModelForCausalLM,AutoTokenizer
 torch.set_num_threads(a.threads); torch.manual_seed(a.seed); np.random.seed(a.seed)
 device='cuda' if torch.cuda.is_available() else 'cpu'
 sys.path.insert(0,str(src/'experiment1'))
 import baselines as author
 from evaluate import applied,edit_stats
 if a.model_dir:
  model_dir=a.model_dir.resolve(); rev_ok=False
  if not model_dir.is_dir(): raise ValueError('Missing local model directory')
 else:
  model_dir=Path(snapshot_download(MODEL_ID,revision=MODEL_REVISION,token=False,local_dir=work/'model',allow_patterns=['config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','model.safetensors','pytorch_model.bin']))
  rev_ok=True
 save(out/'model_receipt.json',{'model':MODEL_ID,'revision':MODEL_REVISION,'downloaded_by_revision':rev_ok,'files':[{'name':p.name,'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(model_dir.iterdir()) if p.is_file()]})
 tok=AutoTokenizer.from_pretrained(model_dir,local_files_only=True)
 model=AutoModelForCausalLM.from_pretrained(model_dir,local_files_only=True,torch_dtype=torch.float32).to(device).eval(); model.requires_grad_(False)
 if model.config.model_type!='gpt_neox' or model.config.hidden_size!=128 or model.config.intermediate_size!=512: raise ValueError('TP0 indexing requires Pythia-14M dimensions 128 and 512')
 ref=copy.deepcopy(model); ev=SimpleNamespace(model=model,ref=ref,tok=tok)
 base_state={k:v.detach().clone() for k,v in model.state_dict().items()}
 counts={'forward_calls':0,'forward_sequences':0,'input_tokens':0,'backward_calls':0,'forbidden_backward_attempts':0}
 grad_allowed=[False]; records=[]; patch_arrays={}; patch_manifest=[]
 def counted(mod,args,kwargs):
  x=kwargs.get('input_ids'); x=args[0] if x is None and args else x
  counts['forward_calls']+=1
  if x is not None:
   counts['input_tokens']+=int(x.numel()); counts['forward_sequences']+=int(x.shape[0]) if x.ndim>=2 else 1
 hooks=[m.register_forward_pre_hook(counted,with_kwargs=True) for m in (model,ref)]
 orig_grad,orig_backward=torch.autograd.grad,torch.autograd.backward
 def wrap_grad(fn):
  def wrapped(*args,**kwargs):
   if not grad_allowed[0]:
    counts['forbidden_backward_attempts']+=1; raise RuntimeError('Backward forbidden in direct-edit branch')
   counts['backward_calls']+=1; return fn(*args,**kwargs)
  return wrapped
 torch.autograd.grad,torch.autograd.backward=wrap_grad(orig_grad),wrap_grad(orig_backward)
 def sync():
  if device=='cuda': torch.cuda.synchronize()
 def lp(texts,net=model):
  return torch.stack([author.last_lp(net,tok(t,add_special_tokens=False)['input_ids']).cpu() for t in texts])
 def metrics(prompt,prefixes,keep,target,base_keep):
  x=lp([prompt]+[p+prompt for p in prefixes]); other=x.clone(); other[:,target]=-1e9; mg=x[:,target]-other.max(-1).values; k=lp(keep)
  return {'target_top1':bool(int(x[0].argmax())==target),'target_margin':float(mg[0]),'prefix_hits':int((x[1:].argmax(-1)==target).sum()),'prefix_count':len(prefixes),'preservation_top1':float((k.argmax(-1)==base_keep.argmax(-1)).float().mean()),'preservation_kl':float((base_keep.exp()*(base_keep-k)).sum(-1).mean())}
 def build_record(fn):
  sync(); t=time.perf_counter(); c=dict(counts); e,info=fn(); sync()
  return {'edit':e,'info':info,'build_seconds':time.perf_counter()-t,'build_counts':{k:counts[k]-c[k] for k in counts}}
 def control(edit,reverse,seed):
  rng=np.random.default_rng(seed); params=dict(model.named_parameters()); result={}
  for n,(fi,new) in edit.items():
   old=params[n].detach().view(-1)[torch.as_tensor(fi,device=device)].cpu().numpy().copy(); d=new.astype(np.float64)-old.astype(np.float64)
   if reverse: d=-d
   else:
    v=rng.standard_normal(d.shape); d=v*np.linalg.norm(d)/max(np.linalg.norm(v),1e-30)
   result[n]=(fi.copy(),(old+d).astype(np.float32))
  return result
 def unchanged_region(edit):
  for n,v in model.state_dict().items():
   if n not in edit:
    if not torch.equal(v,base_state[n]): return False
   else:
    mask=torch.ones(v.numel(),dtype=torch.bool,device=device); mask[torch.as_tensor(edit[n][0],device=device)]=False
    if not torch.equal(v.view(-1)[mask],base_state[n].view(-1)[mask]): return False
  return True
 def export_patch(row_id,method,edit):
  entry={'task':row_id,'method':method,'tensors':[]}; params=dict(model.named_parameters())
  for j,(n,(fi,new)) in enumerate(edit.items()):
   key=f'p{len(patch_manifest)}_t{j}'; old=params[n].detach().view(-1)[torch.as_tensor(fi,device=device)].cpu().numpy().copy()
   patch_arrays[key+'_idx']=fi; patch_arrays[key+'_new']=new; patch_arrays[key+'_old']=old
   entry['tensors'].append({'name':n,'array_prefix':key,'shape':list(params[n].shape)})
  patch_manifest.append(entry)
 def same_support_bp(item,d,j):
  layer=model.config.num_hidden_layers-1; prefix=f'gpt_neox.layers.{layer}.mlp.'
  names=[prefix+'dense_h_to_4h.weight',prefix+'dense_h_to_4h.bias',prefix+'dense_4h_to_h.weight']
  params=dict(model.named_parameters()); wi,bi,wo=[params[n].detach().clone() for n in names]
  initial=torch.cat([wi[j],bi[j:j+1],wo[:,j]])
  pos=d['pos']; neg=d['neg']; seqs=pos+neg; length=max(map(len,seqs))
  x=torch.tensor([s+[0]*(length-len(s)) for s in seqs],device=device)
  mask=torch.tensor([[1]*len(s)+[0]*(length-len(s)) for s in seqs],device=device)
  last=mask.sum(1)-1; ar=torch.arange(len(seqs),device=device); ix=torch.tensor([j],device=device)
  with torch.no_grad():
   base_neg=torch.log_softmax(ref(input_ids=x,attention_mask=mask).logits[ar,last].float(),-1)[len(pos):]
  grad_allowed[0]=True
  try:
   with torch.enable_grad():
    delta=torch.zeros_like(initial,requires_grad=True); opt=torch.optim.Adam([delta],lr=0.05); losses=[]
    for step in range(32):
     opt.zero_grad(set_to_none=True); v=initial+delta
     replace={names[0]:wi.index_copy(0,ix,v[:128].reshape(1,128)),names[1]:bi.index_copy(0,ix,v[128:129]),names[2]:wo.index_copy(1,ix,v[129:].reshape(128,1))}
     logits=torch.func.functional_call(model,replace,(),{'input_ids':x,'attention_mask':mask}).logits[ar,last]
     logp=torch.log_softmax(logits.float(),-1)
     nll=-logp[:len(pos),item['target_id']].mean(); kl=(base_neg.exp()*(base_neg-logp[len(pos):])).sum(-1).mean()
     loss=nll+kl; loss.backward(); opt.step(); losses.append(float(loss.detach()))
    v=(initial+delta.detach()).cpu().numpy().astype(np.float32)
  finally:
   grad_allowed[0]=False
  edit={names[0]:(np.arange(j*128,(j+1)*128,dtype=np.int64),v[:128]),names[1]:(np.array([j],dtype=np.int64),v[128:129]),names[2]:(np.arange(128,dtype=np.int64)*512+j,v[129:])}
  return edit,{'steps':32,'optimizer':'Adam','lr':0.05,'kl_weight':1.0,'layer':layer,'neuron':j,'allowed_coordinates':257,'loss_history':losses,'early_stopping':False}
 try:
  with torch.no_grad():
   for row in FIXTURE['tasks'][:a.tasks]:
    prompt=row['prompt']; ids=tok(row['target_text'],add_special_tokens=False)['input_ids']; b=lp([prompt],ref)[0]
    if len(ids)!=1 or ids[0]==int(b.argmax()):
     records.append({'id':row['id'],'status':'skipped','reason':'Target must be one token different from base top1'}); continue
    target=ids[0]; item={'prompt':prompt,'target_id':target,'top1_id':int(b.argmax())}
    train=FIXTURE['train_prefixes']; dev=FIXTURE['dev_preservation']; base_dev=lp(dev,ref); cand={}
    for tau in author.C.TEMPLATE_TAUS:
     cand[f'tp0_tau_{tau}']=build_record(lambda tau=tau:author.template(ev,item,tau,model.config.num_hidden_layers-1))
    d={'pos':[tok(p+prompt)['input_ids'] for p in ['']+train],'neg':[tok(p)['input_ids'] for p in dev]}
    cand['tp0plus']=build_record(lambda:author.template_plus(ev,item,d,author.C.TEMPLATE_PLUS_TAU))
    j=cand['tp0plus']['info']['neuron']
    cand['same_support_bp']=build_record(lambda:same_support_bp(item,d,j))
    support_ref=cand['tp0plus']['edit']
    for n,e in cand['same_support_bp']['edit'].items():
     if n not in support_ref or not np.array_equal(e[0],support_ref[n][0]): raise AssertionError('BP support differs from direct editor')
    for v in cand.values():
     v['stats']=edit_stats(model,v['edit'])
     with applied(model,v['edit']): v['dev']=metrics(prompt,train,dev,target,base_dev)
    eligible=[(k,v) for k,v in cand.items() if v['dev']['target_top1'] and v['dev']['preservation_top1']>=FIXTURE['min_dev_preservation']]
    selected=max(eligible,key=lambda kv:(kv[1]['dev']['prefix_hits'],-kv[1]['dev']['preservation_kl'],-kv[1]['stats']['L2']))[0] if eligible else 'original'
    # Freeze the choice before held-out scores or preservation are computed.
    ce=cand['tp0plus']['edit']
    cand['tp0plus_reverse']=build_record(lambda:(control(ce,True,a.seed),{'control':'same support, reversed delta'}))
    cand['tp0plus_random']=build_record(lambda:(control(ce,False,a.seed),{'control':'same support, tensor-wise matched delta L2 before float32 rounding'}))
    test=FIXTURE['test_preservation']; base_test=lp(test,ref)
    record={'id':row['id'],'status':'evaluated','prompt':prompt,'target':row['target_text'],'base_top1':tok.decode([item['top1_id']]),'selected_on_dev':selected,'base_dev':metrics(prompt,train,dev,target,base_dev),'base_test':metrics(prompt,FIXTURE['test_prefixes'],test,target,base_test),'candidates':{}}
    for k,v in cand.items():
     e=v.pop('edit'); export_patch(row['id'],k,e); v.setdefault('stats',edit_stats(model,e))
     with applied(model,e):
      v['test']=metrics(prompt,FIXTURE['test_prefixes'],test,target,base_test)
      v['full_checkpoint_unchanged_outside_support']=unchanged_region(e)
      if not v['full_checkpoint_unchanged_outside_support']: raise AssertionError('Mutation outside allowed patch support')
     v['rollback_exact']=all(torch.equal(x,base_state[n]) for n,x in model.state_dict().items())
     if not v['rollback_exact']: raise AssertionError('Rollback did not restore full checkpoint')
     record['candidates'][k]=v
    parent=record['candidates']['tp0plus']
    for k in ('tp0plus_reverse','tp0plus_random'):
     v=record['candidates'][k]; v['depends_on']='tp0plus'
     v['parent_inclusive_build_seconds']=parent['build_seconds']+v['build_seconds']
     v['parent_inclusive_build_counts']={n:parent['build_counts'][n]+v['build_counts'][n] for n in counts}
     v['actual_delta_l2_ratio_to_tp0plus']=v['stats']['L2']/parent['stats']['L2'] if parent['stats']['L2'] else None
    record['original']={'build_seconds':0.0,'build_counts':{n:0 for n in counts},'stats':{'L0':0,'L2':0.0},'dev':record['base_dev'],'test':record['base_test']}
    record['selected_test']=record['base_test'] if selected=='original' else record['candidates'][selected]['test']
    record['selection_frozen_before_test']=True
    records.append(record)
    save(out/'results.json',{'status':'in_progress','records':records,'counts':counts})
    print(json.dumps({'task':row['id'],'selected_on_dev':selected,'full_checkpoint_restored':True}),flush=True)
 finally:
  torch.autograd.grad,torch.autograd.backward=orig_grad,orig_backward
  for h in hooks: h.remove()
 np.savez_compressed(out/'patches.npz',**patch_arrays); save(out/'patch_manifest.json',patch_manifest)
 result={'status':'completed','experiment':'official_tp0_tp0plus_independent_fixture','paper_table_reproduction':False,'source_commit':SOURCE_COMMIT,'model':MODEL_ID,'revision':MODEL_REVISION,'downloaded_by_revision':rev_ok,'device':device,'seed':a.seed,'tasks_requested':a.tasks,'tasks_evaluated':sum(r['status']=='evaluated' for r in records),'torch':torch.__version__,'transformers':transformers.__version__,'seconds_total':time.monotonic()-start,'counts':counts,'runtime_dependencies':dependencies,'uses_api_key':False,'records':records,'scope':PROTOCOL['interpretation']}
 save(out/'results.json',result)
 save(out/'artifacts.json',{'files':[{'name':p.name,'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(out.iterdir()) if p.is_file()]})
 print(json.dumps({'status':'completed','output':str(out),'evaluated':sum(r['status']=='evaluated' for r in records),'counts':counts}),flush=True)

ARTIFACT_NAMES=('source_receipt.json','fixture.json','protocol.json','model_receipt.json','results.json','patches.npz','patch_manifest.json','artifacts.json','failure.json')

def main():
 start=time.monotonic(); cwd=Path.cwd().resolve()
 a=SimpleNamespace(output=Path(tempfile.mkdtemp(prefix='wsp_tp0_run_',dir=cwd)),model_dir=None,tasks=6,threads=2,seed=20261225,deadline_seconds=560)
 os.environ['HF_HUB_DOWNLOAD_TIMEOUT']='45'; os.environ['HF_HUB_ETAG_TIMEOUT']='20'; os.environ['TOKENIZERS_PARALLELISM']='false'
 def expired(signum,frame): raise TimeoutError('Explicit 560-second deadline including dependencies and download reached')
 signal.signal(signal.SIGALRM,expired); signal.alarm(max(1,a.deadline_seconds-int(time.monotonic()-start)))
 error=None
 try: execute(a,a.output,start)
 except BaseException as e:
  error=e
  save(a.output/'failure.json',{'status':'failed','error_type':type(e).__name__,'error':str(e),'seconds':time.monotonic()-start,'run_directory':str(a.output),'source_commit':SOURCE_COMMIT,'model_revision':MODEL_REVISION})
  traceback.print_exc()
 finally:
  signal.alarm(0)
  files=[p for p in sorted(a.output.iterdir()) if p.is_file() and p.name in ARTIFACT_NAMES and p.name!='artifacts.json']
  save(a.output/'artifacts.json',{'status':'failed' if error else 'completed','run_directory':str(a.output),'files':[{'name':p.name,'bytes':p.stat().st_size,'sha256':sha(p)} for p in files]})
  copied=[]
  for name in ARTIFACT_NAMES:
   src=a.output/name
   if src.is_file():
    shutil.copy2(src,cwd/name); copied.append(name)
  print(json.dumps({'artifact_delivery':'cwd','status':'failed' if error else 'completed','files':copied,'elapsed_seconds_including_delivery':time.monotonic()-start}),flush=True)
 if error is not None: raise SystemExit(1)

if __name__=='__main__': main()
