"""Independent reproduction of US1 plus two simultaneous training deficiencies."""
import io,gzip,os,json,sys,hashlib,time,urllib.request,traceback,copy
from pathlib import Path
record={}
def save():Path("result.json.gz").write_bytes(gzip.compress(json.dumps(record,allow_nan=False).encode(),mtime=0))
def run():
 import torch as t,numpy as np,torch.nn as nn
 t.set_num_threads(2)
 record.update(torch=t.__version__,np=np.__version__,data=[],runs=[])
 def digest(b):return hashlib.sha256(b).hexdigest()
 def get(f,m,h):
  for root in ['https://storage.googleapis.com/tensorflow/tf-keras-datasets/','https://raw.githubusercontent.com/zalandoresearch/fashion-mnist/master/data/fashion/']:
   try:
    with urllib.request.urlopen(root+f+'.gz',timeout=35)as answer:b=answer.read()
    assert hashlib.md5(b).hexdigest()==m
    record['data'].append([f,root,digest(b)])
    a=np.frombuffer(gzip.decompress(b),np.uint8,offset=h).copy()
    return t.from_numpy(a).reshape(-1,784).float()/255 if h==16 else t.from_numpy(a).long()
   except Exception as e:record.setdefault('read_error',[]).append([f,type(e).__name__])
  raise ValueError("dataset unavailable")
 X=get('train-images-idx3-ubyte','8d4fb7e6c68d591d4c3dfef9ec88bf0d',16)
 Y=get('train-labels-idx1-ubyte','25c81989df183df01b3e8a0aad5dffbe',8)
 Xte=get('t10k-images-idx3-ubyte','bef4ecab320f06d8554ea6380940ec79',16)
 Yte=get('t10k-labels-idx1-ubyte','bb300cfdad3c16e7a12a480ee83cd310',8)
 assert len(Y)==len(X)==60000 and len(Yte)==len(Xte)==10000
 G=t.Generator().manual_seed(42);groups=[];va=[];re=[]
 for i in range(10):
  u=t.where(Y==i)[0];v=u[t.randperm(len(u),generator=G)]
  re.extend(v[:20].tolist());va.extend(v[20:618].tolist());groups.append(v[618:])
 record['split']=[digest(t.tensor(q).numpy().tobytes())for q in (re,va)]
 Xv=X[va];Yv=Y[va];Xr=X[re];Yr=Y[re]
 for seed in (71023,86304,15924):
  for C in ((1,4),(3,7),(0,8),()):
   tic=time.monotonic()
   t.manual_seed(seed);model=nn.Sequential(nn.Linear(784,32),nn.ReLU(),nn.Linear(32,10))
   opt=t.optim.Adam(model.parameters(),lr=.001)
   ids=t.cat([v[:54]if j in C else v for j,v in enumerate(groups)])
   gen=t.Generator().manual_seed(seed+100000);acc=[]
   init=digest(b''.join(q.detach().numpy().tobytes()for q in model.parameters()))
   for e in range(7):
    for ix in ids[t.randperm(len(ids),generator=gen)].split(256):
     opt.zero_grad()
     loss=nn.functional.cross_entropy(model(X[ix]),Y[ix]);loss.backward();opt.step()
    with t.no_grad():
     val=int((model(Xv).argmax(1)==Yv).sum())
     if not acc or val>max(acc):best=copy.deepcopy(model.state_dict())
     acc.append(val)
   model.load_state_dict(best)
   row=dict(seed=seed,target=C,init=init,sha=digest(b''.join(q.detach().numpy().tobytes()for q in model.parameters())),validation=acc,epoch=1+acc.index(max(acc)),seconds=time.monotonic()-tic,n=len(ids))
   def recall(z,y):
    pred=z.argmax(1);return t.bincount(y[pred==y],minlength=10).tolist()
   with t.no_grad():
    features=[model[:2](x) for x in (Xr,Xv,Xte)]
    z,va0,te0=[model[2](v)for v in features]
    row.update(base=[recall(va0,Yv),recall(te0,Yte)],arms={})
   record['runs'].append(row);save()
   # Locate before consulting target identity. Each method gets the same nine nonzero trials.
   with t.no_grad():
    other=z.clone();other[t.arange(len(Yr)),Yr]=-t.inf
    margin=z[t.arange(len(Yr)),Yr]-other.amax(1)
    pred=t.where(margin.view(10,-1).mean(1)<-1)[0]
    row['located']=pred.tolist()
    if len(pred)==0:continue
    h=features[0].double();layer=model[2];w=layer.weight.clone();b=layer.bias.clone()
    def assess(delta,bias):
     layer.weight[pred]=w[pred]+delta.float();layer.bias[pred]=b[pred]+bias.float()
     res=[recall(model[2](x),y) for x,y in zip(features[1:],(Yv,Yte))]
     layer.weight.copy_(w);layer.bias.copy_(b)
     assert t.equal(layer.weight,w) and t.equal(layer.bias,b)
     return res
    d=[];scalar=[];naive=[];t0=time.perf_counter()
    for i in pred:
     pos=Yr==i;Xp=h[pos];Yneg=h[~pos]
     r=(3-margin[pos].double()).clamp_min(0)
     a=Xp.T@Xp/len(Xp);g=Yneg.T@Yneg/len(Yneg)
     def solve(k):
      m=a+k*g
      return t.linalg.solve(m+.01*m.trace()/32*t.eye(32,dtype=h.dtype),Xp.T@r/len(Xp))
     d.append(solve(1.));naive.append(solve(0.));scalar.append(r.mean())
    d=t.stack(d);scalar=t.stack(scalar);naive=t.stack(naive);row['analytic_s']=time.perf_counter()-t0
    random=t.randn(d.shape,dtype=d.dtype,generator=t.Generator().manual_seed(3127))
    random*=d.norm(dim=1,keepdim=True)/random.norm(dim=1,keepdim=True)
    for name,di,bi in [('protected',d,0*scalar),('positive_only',naive,0*scalar),('bias',0*d,scalar),('random',random,0*scalar)]:
     row['arms'][name]=[assess(di*a/6,bi*a/6)for a in range(1,10)]
   # Identical writable rows and repair labels, no bias, same validation menu count.
   wt=nn.Parameter(w[pred].clone());opt=t.optim.Adam([wt],lr=.01);log=[];t0=time.perf_counter()
   for k in range(1,257):
    opt.zero_grad()
    wg=w.index_copy(0,pred,wt)
    loss=nn.functional.cross_entropy(nn.functional.linear(features[0],wg,b),Yr);loss.backward();opt.step()
    if k&(k-1)==0:
     with t.no_grad():log.append(assess(wt-w[pred],0*scalar))
   row['adam_s_including_eval']=time.perf_counter()-t0;row['arms']['adam']=log
   assert all(len(v)==9 for v in row['arms'].values())
   save()
 record['complete']=True
try:run()
except Exception as e:record['failure']=[type(e).__name__,str(e)[:150],traceback.extract_tb(e.__traceback__)[-1].lineno]
save()
