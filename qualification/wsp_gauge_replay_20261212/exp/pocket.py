"""Read pinned historical activations on pocket4. Only a new offline output directory is writable."""
from pathlib import Path as P
import os,io,sys,hashlib,json,gzip,time,base64,tempfile
os.umask(0o077)
os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")
import torch,torch.nn.functional as F,numpy as np
from safetensors import safe_open
from safetensors.torch import load,load_file
torch.set_num_threads(1);torch.set_num_interop_threads(1)
cfg=json.load(sys.stdin)
sha=lambda b:hashlib.sha256(b).hexdigest()
st=time.monotonic
norm=np.linalg.norm
def pin(p,h):
 b=P(p).read_bytes();assert sha(b)==h,(p,sha(b),h);return b
def guard():assert int(P('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])>2100000
guard()
with P(cfg['base']).open('rb')as f:assert hashlib.file_digest(f,'sha256').hexdigest()==cfg['base_sha256']
source=pin(cfg['latest']['path'],cfg['latest']['sha256'])
origin=load(source)
D=P(cfg['out'])
with safe_open(cfg['base'],framework='pt',device='cpu')as f:
 w={k:f.get_tensor(k).float()for k in f.keys()if k.startswith(('scorer.1.','scorer.3.','act_head.'))}
p1='model.scorer.1.';p3='model.scorer.3.';p2='model.act_head.2.'
def save(name,b):
 p=D/name
 if not p.exists():
  with p.open('xb')as f:f.write(b)
 assert p.read_bytes()==b
def emit(doc):
 buf=io.BytesIO();np.savez(buf,**doc);v=buf.getvalue()
 print('BUNDLE',sha(v),base64.b64encode(gzip.compress(v,compresslevel=6,mtime=0)).decode(),flush=True)
def paths(part):
 if part=='past':
  for k in 'bgh':
   p=P(str(P.home())+'/work/wsp-pocket-blind-17e0c952b2f7-r2'+k)
   yield (p/'recovery'if k=='g'else p),cfg['groups'][k][0]
 if part=='grid':
  yield P(str(P.home())+'/work/wsp-r6-1212-a91f'),cfg['test']
  yield P(str(P.home())+'/work/wsp-r7-1212-tk/gh'),cfg['gh']
  for k,h in cfg['sets'].items():yield P(str(P.home())+'/work/wsp-'+k),h
 if part=='future':yield P(cfg['fresh']),cfg['fresh_scores']
def data(part):
 rows=[];sources=[]
 for d,h in paths(part):
  doc=json.loads(pin(d/'scores.json',h));assert doc['adapter_hashes']['latest']==sha(source)
  blocks=doc.get('cache_blocks')or[dict(name='cache.npz',sha256=doc['cache_sha256'])]
  pt=0
  for v in blocks:
   guard()
   with np.load(io.BytesIO(pin(d/v['name'],v['sha256'])))as f:
    Hs=f['H_parent']
    for z,s,H,x in zip(f['z'],f['s0'],Hs,f['h'],strict=True):
     q=doc['rows'][pt];pt+=1
     i=q['anchor_ms']
     if part=='past' and str(i)not in cfg['labels']:continue
     assert (i<1794873600000) if part=='past' else i>0
     old=q['outputs']['latest']
     rows.append((i,z,s,H,x,old['price'],old['act']))
   sources.append([str(d),v['name'],v['sha256']])
  assert pt==len(doc['rows'])
 rows.sort(key=lambda r:r[0]);assert len(rows)==len(set(q[0]for q in rows))
 batch=[torch.as_tensor(np.stack(u)) for u in zip(*rows)]
 batch[5:]=[x.float()for x in batch[5:]]
 return batch,sources
def branch(t,x,p):return F.linear(F.linear(x,t[p+'A']),t[p+'B'])
def lin(x,k):return F.linear(x,w[k+'.weight'],w[k+'.bias'])
def hidden(b,t):return torch.cat((F.gelu(b[2]+branch(t,b[1],p1)),b[3][...,4:]),dim=-1)
def logits(h,t):return (lin(h,'scorer.3')+branch(t,h,p3)).squeeze(-1)
def act(x,p,t):
 q=p.softmax(-1);u=q.topk(2,-1).values
 v=torch.stack([u[:,0],u[:,0]-u[:,1],-(q*torch.log(q.clamp_min(1e-9))).sum(-1)/torch.log(torch.tensor([7.])),torch.full_like(u[:,0],7./255.)],1)
 g=F.gelu(lin(torch.cat([x,v],1),'act_head.0'))
 return lin(g,'act_head.2')+branch(t,g[:,:64],p2)
@torch.no_grad()
def replay(b,t):
 p=[];a=[]
 for i in range(len(b[0])):
  r=[v[i:i+1]for v in b];z=logits(hidden(r,t),t);p.append(z);a.append(act(r[4],z,t))
 return torch.cat(p),torch.cat(a)
def check(b):
 p,a=replay(b,origin)
 assert torch.equal(p,b[5])and torch.equal(a,b[6]),(p.sub(b[5]).abs().max(),a.sub(b[6]).abs().max())
def center(h):return h-h.mean(1,keepdims=True)
def get(t,p):return t[p+'B'].double().numpy()@t[p+'A'].double().numpy()

dest=P.home()/'work/wsp-r11-b8357a-full'
arch=pin(dest/'panel488.gz','fdea9212d6a4d4fdc5fcf748a998c168517e66e6d98a6c0ae54910cd1161f771')
pack=json.loads(gzip.decompress(arch));keep={r['slot']:r for r in pack['rows']if r['slot']>=32}



D.mkdir(exist_ok=True,parents=True)
t,src=data('past');check(t)
times=t[0].numpy()
Y=torch.tensor([cfg['labels'][str(i)] for i in times])
assert len(Y)==177 and max(times)+316000<min(r['anchor_ms']for r in keep.values())
g,gs=data('grid');check(g)
assert len(g[0])==1173
assert pack['meta']['adapter']==sha(source)
saved={}
for name,digest in pack['blocks']:
 with np.load(io.BytesIO(pin(dest/name,digest)))as d:
  for i,z,s,h in zip(d['ix'],d['Z'],d['S'],d['H'],strict=True):
   if i in keep:saved[i]=z.copy(),s.copy(),h.copy()
ix=sorted(keep);assert sorted(saved)==ix and len(ix)==399
Z,S,H=[torch.tensor(np.stack(u)) for u in zip(*(saved[i]for i in ix))]
assert torch.equal(torch.cat([F.gelu(s[None])for s in S]),H[:,:,:4]) or (F.gelu(S)-H[:,:,:4]).abs().max()<1.e-5
expect=torch.tensor([keep[i]['z'][:7]for i in ix])
def rowfn(h,q):return torch.cat([logits(r[None],q) for r in h])
assert torch.equal(rowfn(H,origin),expect)
def score_a(q):
 # S already includes latest branch. An alternative has one extra f32 subtraction/addition.
 if torch.equal(q[p1+'A'],origin[p1+'A']) and torch.equal(q[p1+'B'],origin[p1+'B']): h=H
 else:h=torch.cat((F.gelu(S+(branch(q,Z,p1)-branch(origin,Z,p1))),H[...,4:]),2)
 return rowfn(h,q)
D0=P(cfg['latest']['path']).parents[2]
files=sorted(D0.glob('*/artifact/adapter.safetensors'),key=lambda k:k.stat().st_mtime_ns)
blocks=[];info=[];pool=[]
for p in files:
 b=p.read_bytes();j=json.loads(p.with_name('candidate.json').read_bytes())
 assert sha(b)==j['adapter_sha256'] and not j['broker_orders_sent']
 blocks.append(b);pool.append(load(b))
 info.append([j['parent_id'],j['base_id'],j['candidate_id'],sha(b),j['created_at_ms']])
root=sha(b''.join(blocks))
assert root=='d517757b61a54e5f14d6ab4c5db306dfc18fb933a611381f09558231fbee2bd1'
assert blocks[-1]==source and len(set((j[0],j[1])for j in info))==1 and len(pool)==114
assert max(j[-1] for j in info)<min(times)
def encode(q):
 buf=bytearray(source);start=8+int.from_bytes(buf[:8],'little');layout=json.loads(buf[8:start])
 for k,v in q.items():
  l,r=layout[k]['data_offsets']
  assert torch.isfinite(v).all() and v.shape==origin[k].shape
  buf[start+l:start+r]=v.detach().float().numpy().astype('<f4').tobytes()
 return bytes(buf)
assert encode(origin)==source
def merge(pool):
 avg={};err={}
 for k in [p1,p3,p2]:
  X=np.mean([get(q,k)for q in pool],0);r=origin[k+'A'].shape[0]
  u,s,v=np.linalg.svd(X,full_matrices=False)
  avg[k+'B']=torch.tensor(u[:,:r]*s[:r]**.5).float();avg[k+'A']=torch.tensor(v[:r]*s[:r,None]**.5).float()
  err[k]=[s.tolist(),float(norm(get(avg,k)-X)/norm(X))]
 return avg,err
def export(name,d):
 buf=io.BytesIO();np.savez_compressed(buf,**d);b=buf.getvalue()
 save(name,b);print('ART',name,len(b),sha(b),flush=True)
