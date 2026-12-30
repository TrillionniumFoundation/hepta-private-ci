# Public Qwen3.5-0.8B weights and public p50c patch only.
info={
 "tensors": [
  {
   "name": "model.language_model.layers.15.mlp.down_proj.weight",
   "shape": [
    1024,
    3584
   ],
   "dtype": "bfloat16",
   "changed_entries": 65260,
   "changed_columns": 64,
   "changed_rows": 1024,
   "relative_change": 0.10635984688997269,
   "base_sha256": "ef60d2c687bab19464dca9c8bfd7777e46ad226df0c9e25643b0bab04b5a1cca",
   "edited_sha256": "82e2d733ea64feaeb4af93a1e065641d3df98b494a8b7576ef2f52e90fe2ee53",
   "submitted_file": "model.language_model.layers.15.mlp.down_proj.weight.npy",
   "form": "sparse"
  },
  {
   "name": "model.language_model.layers.19.mlp.down_proj.weight",
   "shape": [
    1024,
    3584
   ],
   "dtype": "bfloat16",
   "changed_entries": 64928,
   "changed_columns": 64,
   "changed_rows": 1023,
   "relative_change": 0.08106115460395813,
   "base_sha256": "638eedeb701b94aa861f4438e615c07ec6c60ee703db1bfee2de577bb6498c3e",
   "edited_sha256": "8ef3c61bc36af113ad58e89dbb0a4a14dcba5a45cb750c15ab515c82ddd12eb2",
   "submitted_file": "model.language_model.layers.19.mlp.down_proj.weight.npy",
   "form": "sparse"
  }
 ],
 "changed_tensors": 2,
 "changed_entries_total": 130188,
 "note": "changed_entries counts bfloat16 entries whose bits differ from the base model; an entry the edit touched but that rounds back to the same bfloat16 value is not counted"
}
"""Isolated original weight verification and deterministic arithmetic probes."""
import base64,hashlib,json,os,io,gzip,sys,time,urllib.request,re,traceback,shutil
from pathlib import Path
import numpy as np
out={}
def save():
 Path('r16.json.gz').write_bytes(gzip.compress(json.dumps(out,allow_nan=False).encode(),mtime=0))
sha=lambda b:hashlib.sha256(b).hexdigest()
def run():
 os.environ.update(HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
 import torch as t
 t.set_num_threads(2);out.update(torch=t.__version__,cuda=t.cuda.is_available(),files={},matrices=[])
 d=Path('qw14_public');d.mkdir(exist_ok=True)
 api='https://huggingface.co/api/models/Qwen/Qwen3.5-0.8B'
 with urllib.request.urlopen(api,timeout=18)as f:meta=json.load(f)
 ref=meta['sha'];assert ref=='2fc06364715b967f1860aea9cf38778875588b17';assert re.fullmatch(r'[a-f0-9]{40}',ref);out['ref']=ref
 names={x['rfilename']for x in meta['siblings']}
 out['artifacts']=sorted(names);out['stage']='listing';save()
 def fetch(name):
  url='https://huggingface.co/Qwen/Qwen3.5-0.8B/resolve/'+ref+'/'+name
  p=d/name
  with urllib.request.urlopen(url,timeout=110)as resp,p.open('wb')as file:shutil.copyfileobj(resp,file,1<<21)
  with p.open('rb')as f:out['files'][name]=[p.stat().st_size,hashlib.file_digest(f,'sha256').hexdigest()]
  return p
 weights=sorted(n for n in names if n.startswith("model") and n.endswith(".safetensors") and "/"not in n)
 assert weights and len(weights)<12
 if 'model.safetensors.index.json'in names:fetch('model.safetensors.index.json')
 sources=[]
 import safetensors.torch
 for n in weights:
  with urllib.request.urlopen('https://huggingface.co/Qwen/Qwen3.5-0.8B/resolve/'+ref+'/'+n,timeout=105) as f:raw=f.read()
  out['files'][n]=[len(raw),sha(raw)]
  sources.append(raw)
 out['stage']='downloaded';save()
 patch=urllib.request.urlopen("https://raw.githubusercontent.com/RikiyaT/lm_understand-logs/4d09ba6d6a7e891dd8063974dfe81b3d78e3494f/exp8_math/runs/p50c/edit/edit.npz",timeout=25).read();assert sha(patch)=='e92a92aafd1f1068b4fd94aa0fbe081ba3ddea2047ee7bcac7161d861be299e7'
 edits=np.load(io.BytesIO(patch));entries=[]
 for src in sources:
  with io.BytesIO(src)as f:
   pos=int.from_bytes(f.read(8),'little');index=json.loads(f.read(pos))
   for i,item in enumerate(info['tensors']):
    key=item['name']
    if key not in index: continue
    spec=index[key];a,b=spec['data_offsets'];assert spec['shape']==item['shape']and spec['dtype']=='BF16'
    f.seek(8+pos+a);blob=f.read(b-a);assert sha(blob)==item['base_sha256']
    V=np.frombuffer(blob,'<u2').copy();ix=edits['t%d_idx'%i];v=edits['t%d_val'%i]
    old=V[ix].copy();assert np.all(old!=v);V[ix]=v
    assert sha(V.tobytes())==item['edited_sha256']
    entries.append((key,t.from_numpy(V.copy()).reshape(item['shape']).view(t.bfloat16),blob))
    V[ix]=old;assert V.tobytes()==blob
    out['matrices'].append(dict(key=key,source=sha(blob),edited=item['edited_sha256'],restored=sha(V.tobytes()),changed=len(ix)))
 assert len(entries)==2
 out['stage']='weights';save()
 for name in ('config.json','tokenizer.json','tokenizer_config.json','chat_template.jinja','generation_config.json','merges.txt','vocab.json','special_tokens_map.json'):
  if name in names:fetch(name)
 import transformers
 out['lib']=transformers.__version__
 from transformers import AutoTokenizer,AutoModelForCausalLM
 dev='cuda'if t.cuda.is_available()else'cpu'
 dtype=t.float16 if dev=='cuda'else t.float32
 tok=AutoTokenizer.from_pretrained(str(d),local_files_only=True,trust_remote_code=False,padding_side='left')
 from transformers import AutoConfig
 config=AutoConfig.from_pretrained(str(d),local_files_only=True,trust_remote_code=False)
 c=config.text_config
 state={}
 for raw in sources:
  for k,v in safetensors.torch.load(raw).items():
   if k.startswith("model.language_model."):state[k.replace("model.language_model.","model.")]=v
   elif k=="lm_head.weight":state[k]=v
 del raw,src,sources
 if 'lm_head.weight' not in state and c.tie_word_embeddings:state["lm_head.weight"]=state["model.embed_tokens.weight"]
 out.update(stage="state",ntext=len(state));save()
 with t.device("cpu"):
  net=AutoModelForCausalLM.from_config(c,trust_remote_code=False,dtype=dtype)
 net.load_state_dict(state,strict=True)
 del state
 net.to(dev).eval()
 params=dict(net.named_parameters());mats=[]
 for n,val,blob in entries:
  key=next(k for k in params if k.endswith(n.split('language_model.')[1]))
  w=params[key];base=t.from_numpy(np.frombuffer(blob,'<u2').copy()).view(t.bfloat16).reshape(val.shape)
  assert t.equal(w,base.to(w));mats.append((w,w.detach().clone(),val.to(w)))
 net.requires_grad_(False)
 out['device']=t.cuda.get_device_name()
 delta=[v.float()-o.float() for w,o,v in mats];zero=[r*0 for r in delta]
 mask=[r.abs().sum(0)>0 for r in delta]
 assert [int(a.sum()) for a in mask]==[64,64]
 def put(ds):
  for (w,o,v),dlt in zip(mats,ds):w.copy_(o.float()+dlt)
 cols=[d[:,k].float().cpu().numpy()for d,k in zip(delta,mask)]
 mats0=[o[:,k].float().cpu().numpy()for (w,o,v),k in zip(mats,mask)]
 def fit(c):
  U,S,V=np.linalg.svd(c.astype('float64'),full_matrices=False)
  return U[:,0],float(S[0]**2/(S**2).sum())
 (u1,f1),(u2,f2)=[fit(x)for x in cols]
 u,f=fit(np.concatenate(cols,1))
 est=[];out['recovery']=dict(individual=[f1,f2],abs_cos=float(abs(u1@u2)),pooled=f,per_layer=[])
 for u,(w,o,v),k,c,b in zip([u1,u2],mats,mask,cols,mats0):
  e=t.from_numpy(u).to(dev).float()
  d=t.zeros_like(o,dtype=t.float32)
  predicted=-6*(e[:,None]@(e@o.float()[:,k])[None])
  d[:,k]=(o.float()[:,k]+predicted).bfloat16().float()-o.float()[:,k]
  est.append(d)
  proj=-np.outer(u,u@b)
  top=t.topk((e@o.float()).abs(),64).indices
  out['recovery']['per_layer'].append(dict(
    strength=float((proj*c).sum()/(proj*proj).sum()),overlap=int(k[top].sum()),
    relative_error=float(((o.float()+d-v.float()).norm()/t.tensor(np.linalg.norm(c),device=dev))),
    bit_matches=int(((o.float()+d).bfloat16()[:,k]==v.bfloat16()[:,k]).sum())))
 out.update(stage='identified',arms={});save()
 with urllib.request.urlopen('https://huggingface.co/api/datasets/HuggingFaceH4/MATH-500',timeout=30) as f:rev=json.load(f)['sha']
 assert re.fullmatch('[a-f0-9]{40}',rev)
 with urllib.request.urlopen('https://huggingface.co/datasets/HuggingFaceH4/MATH-500/resolve/'+rev+'/test.jsonl',timeout=25) as f:docs=f.read()
 problems=[json.loads(l)for l in docs.splitlines() if l.strip()]
 assert len(problems)==500 and len(set(x['unique_id']for x in problems))==500
 assert rev=='6e4ed1a2a79af7d8630a6b768ec859cb5af4d3be'and sha(docs)=='35dc41080a3680858b27fa7e0533d2d547825316fc5dafe5d316f4ccc5a06132'
 from random import Random
 rng=Random(42634340)
 prompts=[];queries=[];inputs=[]
 for i,q in enumerate(problems):
  ans=str(q['answer']).strip()
  if not re.fullmatch(r'-?(0|[1-9][0-9]*)',ans):continue
  digit=int(ans[-1])
  choices=[d for d in (digit-1,digit+1)if 0<=d<=9 and (d>0 or len(ans.lstrip('-'))==1)]
  foil=ans[:-1]+str(rng.choice(choices));assert int(foil)!=int(ans)
  queries.append([i,ans,foil])
  for a,b in [(ans,foil),(foil,ans)]:
   p=q['problem']+'\nSelect the correct final answer.\nA) '+a+'\nB) '+b+'\nRespond with A or B only.'
   prompts.append(tok.apply_chat_template([{'role':'user','content':p}],tokenize=False,add_generation_prompt=True,enable_thinking=False))
 assert len(queries)==311
 labels=[tok.encode(v,add_special_tokens=False) for v in ['A','B']]
 assert all(len(i)==1 for i in labels)
 codes=[a[0]for a in labels]
 order=sorted(range(len(prompts)),key=lambda i:len(prompts[i]))
 # Fixed public task split, grouped by problem and both answer orders.
 ids=list(range(len(queries)))
 Random(21659).shuffle(ids)
 tr=ids[:32];va=ids[32:64];te=ids[64:160]
 devname=t.cuda.get_device_name()
 out.update(stage='ready',data=[rev,sha(docs)],split=[tr,va,te],arms={},codes=codes,device=devname);save()
 net.requires_grad_(False)
 heads=net.lm_head.weight[codes].float().detach()
 def batches(ix,size):
  ix=sorted([j for k in ix for j in (2*k,2*k+1)],key=lambda i:len(prompts[i]))
  return [(ix[j:j+size],tok([prompts[i] for i in ix[j:j+size]],return_tensors='pt',padding=True).to(dev))for j in range(0,len(ix),size)]
 tests=batches(va+te,16)
 train=batches(tr,4)
 def score(x):return net.model(**x,use_cache=False).last_hidden_state[:,-1].float()@heads.T
 delta=[v.float()-o.float() for w,o,v in mats]
 mask=[r.abs().sum(0)>0 for r in delta]
 assert [int(a.sum()) for a in mask]==[64,64]
 @t.no_grad()
 def setweights(ds):
  for (w,o,v),d in zip(mats,ds):w.copy_(o.float()+d)
 @t.no_grad()
 def test(name,ds):
  setweights(ds)
  if name=='edit':assert all(t.equal(w,v) for w,o,v in mats)
  t.cuda.synchronize();start=time.monotonic();rows=[None]*len(prompts)
  for group,x in tests:
   z=score(x)
   for ix,a in zip(group,z.tolist()):rows[ix]=float(a[0]-a[1])
  out['arms'][name]=dict(margin=[None if a is None else round(a,6)for a in rows],seconds=time.monotonic()-start,norm=[(w.float()-o.float()).norm().item() for w,o,v in mats]);save()
 zero=[r*0 for r in delta]
 try:
  test('base',zero);test('edit',delta)
  test('recover',est)
  setweights(zero);capture={}
  def track(j):
   def pre(mod,args):capture[j]=args[0][:,-1,:][:,mask[j]].detach().float()
   return pre
  hooks=[net.model.layers[layer].mlp.down_proj.register_forward_pre_hook(track(i)) for i,layer in enumerate([15,19])]
  t.cuda.synchronize();t0=time.monotonic()
  X=[];R=[];Y=[]
  with t.no_grad():
   for group,x in train:
    s=score(x)
    X.append(t.cat([capture[j] for j in [0,1]],1))
    R.append(s[:,0]-s[:,1]);Y.extend([1-2*(i%2)for i in group])
  for h in hooks:h.remove()
  X=t.cat(X);assert X.shape==(64,128)
  resid=t.tensor(Y,device=dev)-t.cat(R)
  dH=heads[0]-heads[1];dH/=dH.norm()
  covariance=X.T@X
  solve=t.linalg.solve(covariance+t.eye(128,device=dev)*covariance.diag().mean()*.1,X.T@resid)
  direction=[]
  for a,k,orig in zip(solve.split(64),mask,delta):
   d=t.zeros_like(orig);d[:,k]=dH[:,None]@a[None]
   direction.append(d*orig.norm()/d.norm())
  t.cuda.synchronize();out['fit_seconds']=time.monotonic()-t0
  for st in [.001,.004,.016,.064]:
   test('analytic'+str(st),[h*st for h in direction])
  test('control',[-.016*h for h in direction])
  out.update(stage='BP',bp=[]);save()
  for w,_,_ in mats:w.requires_grad_(True)
  for method in ['small','adam']:
   setweights(zero);current=zero;first=zero;second=zero
   for step in range(1,4):
    t.cuda.synchronize();start=time.monotonic()
    gs=[t.zeros_like(d) for d in delta];losses=[]
    for group,x in train:
     y=t.tensor([i%2 for i in group],device=dev)
     z=score(x)
     loss=t.nn.functional.cross_entropy(z,y)
     losses.append(float(loss.detach()))
     grad=t.autograd.grad(loss*4,[w for w,_,_ in mats])
     for g,h in zip(gs,grad):g.add_(h.float()/(4*len(train)))
    nxt=[];ma=[];mb=[]
    for g,d,m,curr,x1,x2 in zip(gs,delta,mask,current,first,second):
     g[:,~m]=0
     assert t.isfinite(g).all() and g.norm()>0
     m1=.9*x1+.1*g;m2=.999*x2+.001*g.square()
     ma.append(m1);mb.append(m2)
     if method=='small':h=curr-(.003/step**.5)*d.norm()*g/g.norm()
     else:h=curr-3.e-5*(m1/(1-.9**step))/((m2/(1-.999**step)).sqrt()+1.e-8)
     nxt.append(h/max(1.,(h.norm()/d.norm()).item()))
    current=nxt;first=ma;second=mb
    setweights(current)
    t.cuda.synchronize()
    out['bp'].append([method,step,np.mean(losses),time.monotonic()-start])
    if step in (1,3):test(method+str(step),current)
 finally:
  setweights(zero)
  out['restored']=all(t.equal(w,o) for w,o,v in mats);save()
 test('restore',zero)
 out['stage']='complete'
try:run()
except Exception as e:
 out['failure']=[type(e).__name__,str(e).splitlines()[0][:160]if str(e)else'',[(x.name,x.lineno)for x in traceback.extract_tb(e.__traceback__)[-4:]]]
save()
