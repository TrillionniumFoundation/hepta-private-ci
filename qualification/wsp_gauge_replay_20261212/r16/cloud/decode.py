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
 for (w,o,v),k,c,b in zip(mats,mask,cols,mats0):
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

 # Matched inverse-CDF samples, presence penalty on prior generated tokens.
 from random import Random
 rng=Random(8901626)
 pairs=[(rng.randrange(10,100),rng.randrange(10,100))for _ in range(20)]
 prompts=[tok.apply_chat_template([{'role':'user','content':f'Compute {a} + {b}. Finish with the answer in \\boxed{{}}.'}],tokenize=False,add_generation_prompt=True,enable_thinking=True) for a,b in pairs]
 enc=tok(prompts,return_tensors='pt',padding=True).to(dev)
 uniforms=t.tensor(np.random.default_rng(216).random((320,len(pairs),1)),device=dev)
 out.update(pairs=pairs,protocol='320 tokens; coupled top20 p=.95 temp=.6 presence=1.5; new addition; thinking on')
 stop_ids=[tok.eos_token_id]
 if tok.convert_tokens_to_ids('<|im_end|>') is not None:stop_ids.append(tok.convert_tokens_to_ids('<|im_end|>'))
 @t.inference_mode()
 def rollout(name,ds):
  put(ds);t.cuda.synchronize();st=time.monotonic()
  x=enc.input_ids;att=enc.attention_mask;kv=None;steps=[];seen=None
  finished=t.zeros(len(x),device=dev,dtype=t.bool)
  for i in range(320):
   a=net.model(input_ids=x,attention_mask=att,past_key_values=kv,use_cache=True)
   kv=a.past_key_values;assert kv is not None
   z=net.lm_head(a.last_hidden_state[:,-1]).float()
   if seen is None:seen=t.zeros_like(z)
   val,ids=t.topk((z-1.5*seen)/.6,20,dim=1)
   prob=val.softmax(1)
   prob.masked_fill_(prob.cumsum(1)-prob>.95,0)
   cum=(prob/prob.sum(1,keepdim=True)).cumsum(1)
   pick=(cum<uniforms[i]).sum(1,keepdim=True).clamp_max(19)
   x=ids.gather(1,pick)
   x[finished]=stop_ids[0]
   seen.scatter_(1,x,1.)
   for q in stop_ids:finished|=x[:,0]==q
   steps.append(x);att=t.cat((att,t.ones_like(x)),1)
   if bool(finished.all()):break
  t.cuda.synchronize();dur=time.monotonic()-st
  res=[]
  for row,(a,b) in zip(t.cat(steps,1).tolist(),pairs):
   n=next((i for i,c in enumerate(row) if c in stop_ids),len(row))
   s=tok.decode(row[:n]);box=re.findall(r'\\boxed\{\s*(\d+)\s*\}',s)
   def rep(u):return 1-len(set(tuple(u[i:i+8])for i in range(len(u)-7)))/max(1,len(u)-7) if len(u)>=8 else 0.
   res.append(dict(tokens=n,closed='</think>'in s,eos=n<len(row),repeat=rep(row[:n]),correct=bool(box and int(box[-1])==a+b),ids=row[:n]))
  out['arms'][name]=dict(rows=res,seconds=dur);save()
 try:
  for name,d in [('base',zero),('edit',delta),('recovered',est),('scramble',[v.roll(1,1) for v in delta])]:
   rollout(name,d)
 finally:
  put(zero);out['restored']=all(t.equal(w,o)for w,o,v in mats);save()
 out['stage']='complete'
try:run()
except Exception as e:
 out['failure']=[type(e).__name__,str(e).splitlines()[0][:160]if str(e)else'',[(x.name,x.lineno)for x in traceback.extract_tb(e.__traceback__)[-4:]]]
save()
