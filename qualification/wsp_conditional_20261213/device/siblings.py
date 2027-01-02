"""Exchange native sibling adapters over identical archived score inputs."""
data=sorted(P(cfg['adapter']).parents[2].glob('*/artifact/adapter.safetensors'),key=lambda f:f.stat().st_mtime_ns)
blob=[f.read_bytes()for f in data]
manifest=[json.loads(f.with_name('candidate.json').read_bytes())for f in data]
assert len(data)==114 and blob[-1]==source
assert sha(b''.join(blob))=='d517757b61a54e5f14d6ab4c5db306dfc18fb933a611381f09558231fbee2bd1'
assert all(sha(raw)==m['adapter_sha256'] and not m['pnl_reward_used']for raw,m in zip(blob,manifest))
assert all(len(set(m[k]for m in manifest))==1 for k in ['base_id','parent_id'])
act='model.act_head.2.'
def delta(model,key):return eff(model,key)-eff(origin,key)
def low_rank(v):
 v=np.asarray(v).reshape(len(v),-1)
 eigen=np.linalg.eigvalsh(v@v.T).clip(0)[::-1]
 e=eigen/eigen.sum()
 return [float(e[0]),float(e[:2].sum()),float(1./(e@e)),int((np.cumsum(e)<.99).sum()+1)]
V=[];D=[];out=[];ctl=[];base=load(source)
for ind,raw in enumerate(blob):
 guard();m=load(raw)
 assert all(t.isfinite(m[k]).all()and m[k].shape==origin[k].shape for k in m)
 e=[delta(m,k).flatten()for k in [p,q,act]]
 V.append(t.cat(e[:2]).numpy())
 D.append([float(u.norm())for u in e])
 out.append(forward(m)[1].numpy())
 if ind%15==0:print('sibling',ind,flush=True)
for remove in [(p,),(q,),(p,q)]:
 m=load(source)
 for k in remove:m[k+'A'].zero_()
 ctl.append(forward(m)[1].numpy())
assert t.equal(t.tensor(out[-1]),z)
scores=np.array(out+ctl,dtype=float);D=np.asarray(D)
A=Y.numpy();P0=a['part'];j=np.arange(len(Y))
def nll(v):return np.logaddexp.reduce(v,-1)-v[:,j,A]
def summary(x):return np.quantile(x,[0,.1,.5,.9,1],axis=0).tolist()
def metrics(m):
 l=nll(scores)[:,m];hits=(scores[:,m].argmax(-1)==A[m])
 flip=(scores[:,m].argmax(-1)!=scores[113,m].argmax(-1))
 return dict(source=[l[113].mean(),int(hits[113].sum())],
  range_loss=summary(l[:114].mean(-1)),range_hits=summary(hits[:114].sum(-1)),
  mean_probability_loss=float(-np.log(np.exp(-l[:114]).mean(0)).mean()),
  omniscient_loss=float(l[:114].min(0).mean()),omniscient_hits=int(hits[:114].any(0).sum()),
  possible_flips=int(flip[:114].any(0).sum()),pick=[float(l[k].mean()),int(hits[k].sum())],
  drop_pre_post_both=[[float(c.mean()),int(d.sum()),int(e.sum())]for c,d,e in zip(l[-3:],hits[-3:],flip[-3:])])
c=(A>=0)&(P0=='C')
k=nll(scores)[:114,c].mean(1).argmin()
d=scores[:114]-scores[113]
result=dict(num=len(data),distinct=len(set(blob)),effective_delta=summary(D),pick=int(k),rank_w=low_rank(V),rank_class=low_rank(d-d.mean(-1,keepdims=True)),max_change=float(abs(d).max()),panels={b:metrics((A>=0)&(P0==b))for b in 'BCF'})
assert all(f.read_bytes()==b for f,b in zip(data,blob))
print('SIBLINGS',json.dumps(result,allow_nan=False))
