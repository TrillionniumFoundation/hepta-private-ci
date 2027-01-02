"""Two-layer factor intervention. Offline only. Requires an isolated writable workspace."""
import io,sys,os,math,gzip,hashlib,json,time,tempfile
from pathlib import Path as P
if not __debug__: raise RuntimeError('requires checks')
os.umask(0o077)
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
import torch as t,numpy as np
import torch.nn.functional as F
from safetensors import safe_open
from safetensors.torch import load
t.set_num_threads(1);t.set_num_interop_threads(1)
sha=lambda b:hashlib.sha256(b).hexdigest()
def guard():
 assert int(P('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])>2150000
def pin(p,h):
 b=P(p).read_bytes();assert sha(b)==h;return b
guard()
cfg=json.load(sys.stdin)
d=P(cfg['cache']);folder=P(cfg['workspace'])
source=pin(cfg['adapter'],'94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0')
origin=load(source);offset=8+int.from_bytes(source[:8],'little')
meta=json.loads(source[8:offset])
with P(cfg['base']).open('rb')as f:assert hashlib.file_digest(f,'sha256').hexdigest()=='9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204'
with safe_open(cfg['base'],framework='pt',device='cpu')as f:
 w0=f.get_tensor('scorer.3.weight').float();b0=f.get_tensor('scorer.3.bias').float()
p='model.scorer.1.';q='model.scorer.3.'
def eff(a,k):return a[k+'B'].double()@a[k+'A'].double()
def op(a,k,x):return F.linear(F.linear(x,a[k+'A']),a[k+'B'])
def score(h,a):return (F.linear(h,w0,b0)+op(a,q,h)).squeeze(-1)
def seq(h,a):return t.cat([score(r[None],a) for r in h])
def read():
 row=[]
 for directory,digest in [(d,'f4d4724c28bb2a3e4af53b7e4ff44af027df5718252a2eaaba190ff235bb53ea'),(d/'merged','3620228dfce035b4881ad0cdd42f300d9dc8f44ab41ffd104d7e331d80cab175')]:
  doc=json.loads(gzip.decompress(pin(directory/'panel1248.gz',digest)))
  assert doc['meta']['adapter']==sha(source)
  assert doc['inputs']==sha((directory/'inputs.json').read_bytes())
  records={m['slot']:m for m in doc['rows']}
  for name,h in doc['blocks']:
   with np.load(io.BytesIO(pin(directory/name,h))) as b:
    for i,x,s,v in zip(b['ix'],b['Z'],b['S'],b['H'],strict=True):
     k=records.pop(i);row.append([i,k['anchor_ms'],x,s,v,k['z'][:7]])
  assert not records
 return [t.tensor(np.asarray(v))for v in zip(*sorted(row,key=lambda r:r[0]))]
ix,anchor,x,s,h,z=read()
z=z.float()
assert len(ix)==len(ix.unique())==935 and t.equal(seq(h,origin),z)
W=(eff(origin,q)+w0)[0];B=origin[p+'B'].double()
U,sv,R=t.linalg.svd(B,full_matrices=False);Bi=t.linalg.pinv(B)
assert sv[-1]>1e-5 and t.max(abs(U.T@U-t.eye(2)))<1e-10
print('data',len(ix),'preact',s.reshape(-1,4).amin(0),s.reshape(-1,4).amax(0),'W4',W[:4],'svals',sv,'Z',x.norm(dim=-1).amax(),'diff',(F.gelu(s)-h[:,:,:4]).abs().max().item(),flush=True)
assert t.max(abs(F.gelu(s)-h[:,:,:4]))<1e-5
if cfg.get('mode')=='inspect':sys.exit(0)
a=np.load(io.BytesIO(pin(folder/'private.npz',cfg['settled'])))
assert np.array_equal(a['ix'],ix)and np.array_equal(a['anchor'],anchor)
Y=t.tensor(a['y'][:,0]).long();day=t.tensor(np.unique(a['day'],return_inverse=True)[1])
I=t.where((Y>=0)&(t.arange(935)<224))[0]
assert len(I)==200
clock=time.perf_counter
def encode(L,v):
 # Joint ball in effective weight space. Only two A arrays are edited.
 new={p+'A':(origin[p+'A'].double()+Bi@U@L).float(),
      q+'A':(origin[q+'A'].double()+v[None]/origin[q+'B'].item()).float()}
 buf=bytearray(source)
 for k,val in new.items():
  assert list(val.shape)==meta[k]['shape'] and t.isfinite(val).all()
  i,j=meta[k]['data_offsets'];buf[offset+i:offset+j]=val.numpy().astype('<f4').tobytes()
 assert len(buf)==len(source)
 return bytes(buf)
def forward(a):
 shift=op(a,p,x)-op(origin,p,x)
 H=h.clone();H[:,:,:4]=F.gelu(s+shift)
 return H,seq(H,a)
scores=[];weights=[];names=[];summary=[]
def commit(name,r,L,v,elapsed,extra=None):
 guard()
 raw=encode(L,v)
 with tempfile.TemporaryFile(dir=folder)as file:
  file.write(source);file.seek(0);file.write(raw);file.seek(0)
  try:
   stored=file.read();a1=load(stored);assert stored==raw
   assert all(t.equal(a1[k],origin[k])for k in a1 if k not in (p+'A',q+'A'))
   actual=[float((eff(a1,key)-eff(origin,key)).norm())for key in (p,q)]
   assert math.hypot(*actual)<=r+1e-9
   H,logits=forward(a1)
   assert t.isfinite(logits).all()
  finally:
   file.seek(0);file.write(source);file.seek(0);assert file.read()==source
 names.append(name);weights.append(np.frombuffer(raw,'u1'));scores.append(logits.numpy())
 summary.append(dict(name=name,radius=r,norm=actual,changes=[int((origin[k+'A']!=a1[k+'A']).sum()) for k in (p,q)],sha=sha(raw),seconds=elapsed,train_nll=float(F.cross_entropy(logits[I],Y[I])),extra=extra))
 assert t.equal(z,seq(h,origin))
def center(M):return M-M.mean(1,keepdims=True)
X=x[I].double();H=h[I].double();S=s[I].double();old=z[I].double()
T=(F.one_hot(Y[I],7).double()-1/7)*math.log(8.)
def solve(A,target,budget):
 # Equal-weight class contrasts, overdetermined ridge or trust-region boundary.
 A=center(A).reshape(-1,A.shape[-1]);b=center(target).flatten()
 G=A.T@A;d,V=t.linalg.eigh(G);b=V.T@(A.T@b)
 d=d.clamp_min(0)
 lo=0.;hi=float(b.norm())/budget+1.
 for _ in range(65):
  mid=(lo+hi)/2
  if (b/(d+mid)).norm()>budget:lo=mid
  else:hi=mid
 return V@(b/(d+hi))
def true_output(L,v):
 h4=F.gelu(S+X@(U@L).T)
 return old+(h4-H[:,:,:4])@W[:4]+h4@v[:4]+H[:,:,4:]@v[4:]
zero=t.zeros(2,768,dtype=t.float64);v0=t.zeros(768,dtype=t.float64)
commit('base',0,zero,v0,0.)
assert np.array_equal(scores[0],z)and weights[0].tobytes()==source
radii=[.00258,.0258,.129,.4128,2.]
rng=t.Generator().manual_seed(121317)
permuted=Y[I].clone()
for d0 in day[I].unique():
 j=t.where(day[I]==d0)[0];permuted[j]=permuted[j[t.randperm(len(j),generator=rng)]]
def direct_joint(R,target,random=False):
 # Use the two singular modes of the projected open channels plus each individual gate.
 # Choose from 12 plans only by B's centered, nonlinear loss.
 t0=clock()
 v=solve(H,target-old,R)
 best=(float(center(true_output(zero,v)-target).square().mean()),zero,v,'row')
 for frac in (.35,.71):
  key=solve(X,target-old,R*frac)
  if random:key=key[t.randperm(len(key),generator=rng)]
  for j in (0,1,2): # open, open, initially suppressed
   u=U[j]/U[j].norm()
   for sign in (-1,1):
    L=sign*u[:,None]*key
    H1=H.clone();H1[:,:,:4]=F.gelu(S+X@(U@L).T)
    baseline=old+(H1[:,:,:4]-H[:,:,:4])@W[:4]
    v=solve(H1,target-baseline,math.sqrt(R**2-float(L.norm())**2))
    val=float(center(true_output(L,v)-target).square().mean())
    if val<best[0]:best=val,L,v,[frac,j,sign]
 return best[1],best[2],clock()-t0,best[3]
def adam(R,objective,steps=256):
 a=t.zeros(3,768,dtype=t.float64,requires_grad=True)
 opt=t.optim.Adam([a],lr=R/160)
 best=(math.inf,None,None);t0=clock()
 for i in range(steps+1):
  opt.zero_grad();o=true_output(a[:2],a[2])
  loss=F.cross_entropy(o,Y[I]) if objective=='ce' else center(o-T).square().mean()
  if float(loss.detach())<best[0]:best=(float(loss.detach()),a.detach().clone(),i)
  if i==steps:break
  loss.backward();opt.step()
  with t.no_grad(): a*=min(1.,R/max(float(a.norm()),1e-20))
 return best[1][:2],best[1][2],clock()-t0,best[2]
probe=t.optim.Adam([t.zeros(1,requires_grad=True)])
for r in radii:
 R=r*.99999;i=str(r);t0=clock()
 v=solve(H,T-old,R)
 commit('row_'+i,r,zero,v,clock()-t0)
 L,v,sec,choice=direct_joint(R,T)
 commit('joint_'+i,r,L,v,sec,choice)
 commit('pre_'+i,r,L,v0,0)
 commit('post_'+i,r,zero,v,0)
 commit('reverse_'+i,r,-L,v,0)
 for obj in ('mse','ce'):commit('adam_'+obj+'_'+i,r,*adam(R,obj))
 commit('shuffle_'+i,r,*direct_joint(R,(F.one_hot(permuted,7).double()-1/7)*math.log(8.)))
 commit('random_'+i,r,*direct_joint(R,T,True))
 print('done',r,choice,len(names),flush=True)
assert pin(cfg['adapter'],sha(source))==source
def save(name,**data):
 with (folder/name).open('xb')as f:np.savez(f,**data)
save('experiments.npz',weights=weights,z=scores,names=names,y=Y.numpy(),day=day.numpy(),summary=json.dumps(summary))
print('ok',len(names),sha(source),flush=True)
