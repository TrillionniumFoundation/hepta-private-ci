"""Second pass. Run with the intervene.py prefix up to 'radii=['."""
# Same radius, same base and B window. Estimate a class prior without timing labels.
prior=(t.bincount(Y[I],minlength=7).double()+.5).log();prior-=prior.mean()
meanT=prior[None].expand(len(I),7)
def direct(R,target,fast=False):
 t0=clock()
 key=solve(X.mean(0,keepdims=True),target.mean(0,keepdims=True)-old.mean(0,keepdims=True),1.)
 key/=key.norm()
 def read(h1,cur,room):
  if not fast:return solve(h1,target-cur,room)
  J=center(h1).mean(0)
  b=center(target-cur).mean(0)
  L,s,V=t.linalg.svd(J,full_matrices=False)
  a=s*(L.T@b);lo=0;hi=float(a.norm())/room+1
  for _ in range(68):
   mid=(lo+hi)/2
   if (a/(s.square()+mid)).norm()>room:lo=mid
   else:hi=mid
  return V.T@(a/(s.square()+hi))
 v=read(H,old,R)
 def assess(o):
  return float(center(o-target).square().mean()) if target is meanT else float(F.cross_entropy(o,Y[I]))
 best=(assess(true_output(zero,v)),zero,v,'row')
 for j in range(4):
  u=U[j]/U[j].norm()
  for frac in [.35,.71,.9]:
   for sign in (-1,1):
    L=u[:,None]*(frac*R*sign*key)
    H1=H.clone();H1[:,:,:4]=F.gelu(S+X@(U@L).T)
    baseline=old+(H1[:,:,:4]-H[:,:,:4])@W[:4]
    v=read(H1,baseline,R*math.sqrt(1-frac*frac))
    val=assess(true_output(L,v))
    if val<best[0]:best=val,L,v,[j,frac,sign]
 return best[1],best[2],clock()-t0,best[3]
def train(R,obj,kind,init=None,steps=384):
 a=t.zeros(3,768,dtype=t.float64)
 if init is not None:a[:2]=init[0];a[2]=init[1]
 a.requires_grad_()
 best=(math.inf,None,None)
 t0=clock()
 if kind.startswith('adam'):opt=t.optim.Adam([a],lr=R/(160 if kind=='adam' else 1600))
 for i in range(steps+1):
  o=true_output(a[:2],a[2])
  loss=F.cross_entropy(o,Y[I]) if obj=='ce' else center(o-T).square().mean()
  if float(loss.detach())<best[0]:best=(float(loss.detach()),a.detach().clone(),i)
  if i==steps:break
  loss.backward()
  with t.no_grad():
   if kind.startswith('adam'):opt.step()
   else:a-=a.grad*(R*.35/((1+i)**.65*(a.grad.norm()+1.e-20)))
   a*=min(1.,R/max(float(a.norm()),1e-20))
   a.grad=None
 return best[1][:2],best[1][2],clock()-t0,best[2]
probe=t.optim.Adam([t.zeros(1,requires_grad=True)])
for r in [.00258,.129,.4128,2.]:
 R=r*.99999;i=str(r)
 # The fast head sees only class totals and aggregate class-conditional features, with no individual labels.
 L,v,sec,choice=direct(R,meanT,True)
 commit('prior_'+i,r,L,v,sec,choice)
 commit('prior_ls_'+i,r,*direct(R,meanT,False))
 for kind in ('pgd','adam','adam_slow'):
  for obj in ('mse','ce'):
   commit(kind+'_'+obj+'_'+i,r,*train(R,obj,kind))
 commit('warm_pgd_ce_'+i,r,*train(R,'ce','pgd',init=(L,v),steps=64))
 print('done',r,choice,len(names),flush=True)
assert pin(cfg['adapter'],sha(source))==source
with (folder/'refine.npz').open('xb')as f:
 np.savez(f,weights=weights,z=scores,names=names,y=Y.numpy(),day=day.numpy(),summary=json.dumps(summary))
print('ok',len(names),sha(source),flush=True)
