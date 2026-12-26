root=D.parent
panels=[];keys=[];Hs=[];ti=[];xx=[]
for d,n,code in ((root,917,'fb368f3571ecc7c74938cdab2c102860c812ae1faf5ef7056c557ecafb2271c0'),(root/'merged',18,'6d6e168d66613f997f25a997df916dcac94b929e945fed8e8d3d1c07e90eb7ce')):
 meta=json.loads(gzip.decompress(pin(d/'panel1248.gz',cfg['panels'][str(n)])))
 assert meta['source']==sha(pin(d/'launch.py',code)) and meta['meta']['adapter']==sha(source)
 assert meta['inputs']==sha((d/'inputs.json').read_bytes()) and len(meta['rows'])==n
 seen=[]
 for nm,digest in meta['blocks']:
  with np.load(io.BytesIO(pin(d/nm,digest)))as q:
   seen.extend(q['ix']);Hs.extend(q['H'])
 assert seen==[q['slot']for q in meta['rows']]
 keys.extend(seen);xx.extend(q['anchor_ms']for q in meta['rows']);ti.extend(q['z'][:7]for q in meta['rows'])
i=np.argsort(keys);ixs=np.array(keys)[i]
assert len(set(ixs))==935;states=torch.tensor(np.asarray(Hs)[i]);z0=np.asarray(ti)[i]
assert np.array_equal(rowfn(states,origin).numpy(),z0)

# Labels and features for the first B block only. C and F are replay-only.
b=cfg['fit_B'];I=np.asarray(b['pos']);Y=np.asarray(b['y'])
assert len(I)==200 and np.array_equal(np.array(xx)[i][I],b['anchor'])
assert max(I)<224 and min(I)>=0 and len(set(I.tolist()))==200
base=w['scorer.3.weight'].double().flatten().numpy()
base0=base+get(origin,p3).reshape(-1)
beta=origin[p3+'B'].item()
T=(np.eye(7)[Y]-1/7)*np.log(8.)
X=states[I].double().numpy();X-=X.mean(1,keepdims=True)
assert np.max(abs((X@base0)-(z0[I]-z0[I].mean(1,keepdims=True))))<1e-4
Ydiff=T-X@base0
X=X.reshape(-1,768);y=Ydiff.reshape(-1)
clock=st()
U,s,Vt=np.linalg.svd(X,full_matrices=False)
u=U.T@y;elapsed=st()-clock
radii=[.1,norm(base0),2.,20.,200.]
meta=[];res=[]
def commit(name,R,d,dt,lo=None,extra=None):
 guard()
 n=float(norm(d));assert n<=R*(1+1e-9)
 v=base0+d
 q=dict(origin)
 q[p3+'A']=torch.from_numpy(((v-base)/beta)[None]).float()
 raw=encode(q)
 with tempfile.TemporaryFile(dir=str(D))as f:
  f.write(raw);f.flush();f.seek(0)
  try:
   loaded=load(f.read());assert all(torch.equal(origin[k],loaded[k])for k in loaded if k!=p3+'A')
   v2=base+get(loaded,p3).reshape(-1)
   z=rowfn(states,loaded).numpy()
   assert np.isfinite(z).all()
  finally:
   f.seek(0);f.write(source);f.flush();f.seek(0);assert f.read()==source
 score=float(norm(X@(v2-base0)-y)**2)
 actual=float(norm(v2-base0))
 meta.append(dict(arm=name,R=R,delta=n,stored_delta=actual,within=bool(actual<=R),
             original=sha(source),restored=sha(source),edited=sha(raw),seconds=dt,
             before=float(norm(X@d-y)**2),stored=score,lower=lo,slack=extra,rank=int((s>s[0]*1.e-8).sum())))
 res.append(z)
def close(R):
 start=st();l=0.;r=norm(s*u)/R
 def compute(x):return s*u/(s*s+x)
 target=R*(1.-2.e-6)
 r*=2
 for j in range(90):
  x=(l+r)/2
  if norm(compute(x))<=target:r=x
  else:l=x
 d=Vt.T@compute(r)
 primal=norm(X@d-y)**2
 dual=norm(y)**2-np.sum((s*u)**2/(s*s+r))-r*R*R
 err=norm(X.T@(X@d-y)+r*d)
 assert 0<=primal-dual+1.e-7 and err<1.e-5
 commit("closed",R,d,st()-start,float(dual),dict(lam=r,stationarity=float(err)))
for rad in radii:close(rad)
# Projected Adam on identical squared logit targets and on raw classification NLL.
A=torch.from_numpy(X);B=torch.from_numpy(y);lab=torch.tensor(Y)
parent=torch.from_numpy(base0)
for mode in ['Adam_mse','Adam_nll']:
 for R in radii:
  start=st()
  d=torch.zeros(768,dtype=torch.float64,requires_grad=True)
  rate=min(.02,R/96)
  opt=torch.optim.Adam([d],lr=rate)
  best=1.e99
  for j in range(640):
   opt.param_groups[0]['lr']=rate*(.005+.995*np.cos(j*np.pi/1280)**2)
   opt.zero_grad(set_to_none=True)
   loss=((A@d-B)**2).mean()if mode=='Adam_mse'else F.cross_entropy((A@(parent+d)).reshape(-1,7),lab)
   if float(loss.detach())<best:best=float(loss.detach());bestd=d.detach().numpy().copy();step=j
   loss.backward();opt.step()
   with torch.no_grad():
    d.mul_(min(1.,R*(1.-2.e-6)/max(float(d.norm()),1.e-18)))
  commit(mode,R,bestd,st()-start,None,dict(step=step))
assert np.array_equal(rowfn(states,origin).numpy(),z0)and pin(cfg['latest']['path'],sha(source))==source
out=dict(scores=np.array(res),meta=json.dumps(meta),anchor=np.array(xx)[i],parent=z0.astype('<f4'),svd_seconds=elapsed)
buf=io.BytesIO();np.savez(buf,**out);save('fit_b_row.npz',buf.getvalue());emit(out)
