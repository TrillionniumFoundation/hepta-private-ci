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
 Path('result.json.gz').write_bytes(gzip.compress(json.dumps(out,allow_nan=False).encode(),mtime=0))
sha=lambda b:hashlib.sha256(b).hexdigest()
def run():
 os.environ.update(HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
 import torch as t
 t.set_num_threads(2);out.update(torch=t.__version__,cuda=t.cuda.is_available(),files={},matrices=[])
 d=Path('wsp_qmodel');d.mkdir(exist_ok=True)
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
 with urllib.request.urlopen('https://huggingface.co/api/datasets/HuggingFaceH4/MATH-500',timeout=30) as f:rev=json.load(f)['sha']
 assert re.fullmatch('[a-f0-9]{40}',rev)
 with urllib.request.urlopen('https://huggingface.co/datasets/HuggingFaceH4/MATH-500/resolve/'+rev+'/test.jsonl',timeout=25) as f:docs=f.read()
 problems=[json.loads(l)for l in docs.splitlines() if l.strip()]
 assert len(problems)==500 and len(set(x['unique_id']for x in problems))==500
 assert rev=='6e4ed1a2a79af7d8630a6b768ec859cb5af4d3be'and sha(docs)=='35dc41080a3680858b27fa7e0533d2d547825316fc5dafe5d316f4ccc5a06132'
 # Identical prefixes. Teacher-force the canonical answer including its terminator.
 samples=[]
 for i,q in enumerate(problems):
  prompt=tok.apply_chat_template([{'role':'user','content':q['problem']+'\nReturn the final answer only, inside a box.'}],tokenize=False,add_generation_prompt=True,enable_thinking=False)
  pre=tok.encode(prompt,add_special_tokens=False)+tok.encode('\\boxed{',add_special_tokens=False)
  suffix=tok.encode(str(q['answer'])+'}',add_special_tokens=False)
  samples.append((i,pre,suffix))
 out.update(stage='ready',data=[rev,sha(docs)],arms={},device=t.cuda.get_device_name(0),n=len(samples));save()
 order=sorted(samples,key=lambda v:len(v[1])+len(v[2]))
 batches=[]
 for j in range(0,len(order),12):
  group=order[j:j+12];ln=max(len(p)+len(a)-1 for _,p,a in group)
  seq=[];mask=[];targets=[];inds=[];sizes=[]
  for k,(i,p,a)in enumerate(group):
   q=p+a[:-1];b=ln-len(q);seq.append([tok.pad_token_id]*b+q);mask.append([0]*b+[1]*len(q))
   targets.extend(a);inds.extend([(k,x)for x in range(ln-len(a),ln)]);sizes.append(len(a))
  x,m,y,h=[t.tensor(v,device=dev)for v in (seq,mask,targets,inds)]
  batches.append((x,m,y,h,sizes,[i for i,p,a in group]))
 with t.inference_mode():
  try:
   for arm in ['base','edit','only15','only19','reverse','roll','restore']:
    for j,(w,o,v)in enumerate(mats):
     r=v.float()-o.float()
     delta={'base':0*r,'edit':r,'only15':r*(1-j),'only19':r*j,'reverse':-r,'roll':r.roll(37,1),'restore':0*r}[arm]
     w.copy_(o.float()+delta)
     if arm=='edit':assert t.equal(w,v)
    t0=time.monotonic();rows=[None]*len(samples)
    for x,m,y,h,sizes,ii in batches:
     vec=net.model(input_ids=x,attention_mask=m,use_cache=False).last_hidden_state[h[:,0],h[:,1]]
     loss=[];hit=[]
     for a,b in zip(vec.split(192),y.split(192)):
      z=net.lm_head(a).float()
      loss.append(t.nn.functional.cross_entropy(z,b,reduction='none'))
      hit.append(z.argmax(1)==b)
     for ix,a,b in zip(ii,t.cat(loss).split(sizes),t.cat(hit).split(sizes)):
      rows[ix]=[len(a),float(a.sum()),float(a[0]),int(b.sum()),int(b[0]),int(b.all())]
    out['arms'][arm]=dict(rows=rows,seconds=time.monotonic()-t0);save()
  finally:
   for w,o,v in mats:w.copy_(o)
   assert all(t.equal(w,o) for w,o,v in mats)
 assert out['arms']['base']['rows']==out['arms']['restore']['rows']
 out['stage']='complete'
try:run()
except Exception as e:
 out['failure']=[type(e).__name__,str(e).splitlines()[0][:145]if str(e)else'',[(x.name,x.lineno)for x in traceback.extract_tb(e.__traceback__)[-4:]]]
save()
