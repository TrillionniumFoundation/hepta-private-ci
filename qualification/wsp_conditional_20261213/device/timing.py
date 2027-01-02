"""Physical time-only readout. Call via compose.py. Fit only B. No online hooks."""
# To isolate timing, remove original row and project out class means. Inference
# sees only the current marker activations. No hour lookahead is used at inference.
Bset=t.arange(224)
inp=h[Bset].double()
_,sv,vt=t.linalg.svd(center(inp).mean(0),full_matrices=False)
V=vt[:6].T
assert sv[5]>1.e-9 and sv[6]<1.e-8
def residual(x):return x-(x@V)@V.T
X=residual(center(inp))
price=t.tensor(np.asarray(a['pay'][:224],float))
side=t.tensor([-1.,-1.,-1.,0.,1.,1.,1.]).double()
hor=ix[Bset]//4
lab=Y[Bset]
targ=F.one_hot(lab.clamp_min(0),7).double()-1/7
gross=price[:,:,0].clip(-4,4).mean(1)/4
def design(y,valid):
 x1=[];y1=[]
 for k in hor.unique():
  ii=t.where((hor==k)&valid)[0]
  if len(ii)<2:continue
  scale=(len(ii)-1)**-.5
  x1.append((X[ii]-X[ii].mean(0))*scale)
  y1.append((y[ii]-y[ii].mean(0))*scale)
 return t.cat(x1),t.cat(y1),len(x1)
def grad(A,b,budget):
 a=A.reshape(-1,768);b=b.flatten()
 v=t.zeros(768,dtype=t.float64,requires_grad=True)
 t0=clock()
 for i in range(256):
  (a@v-b).square().mean().backward()
  with t.no_grad():
   v-=v.grad*(budget*.4/((i+1)**.6*(v.grad.norm()+1e-30)))
   v.copy_(residual(v));v*=min(1.,budget/max(1e-20,float(v.norm())))
   v.grad=None
 return v.detach(),clock()-t0
# Zero effective row is a degeneracy check, not an exact seven-class intercept.
commit('zero_0',2.,zero,-W,0.)
gen=t.Generator().manual_seed(20261217)
shuffled=targ.clone()
for k in hor.unique():
 ii=t.where((hor==k)&(lab>=0))[0]
 shuffled[ii]=targ[ii[t.randperm(len(ii),generator=gen)]]
for name,target,valid in [('hour',targ,lab>=0),('return',gross[:,None]*side,t.isfinite(gross)),('perm',shuffled,lab>=0)]:
 A,b,n=design(target,valid)
 for radius in [.0258,.129,.4128,1.50]:
  tic=clock();read=residual(solve(A,b,radius))
  elapsed=clock()-tic;idx='_'+str(radius)
  commit(name+idx,2.,zero,read-W,elapsed,[n,len(A)])
  if name!='perm':
   commit(name+'reverse'+idx,2.,zero,-read-W,0.)
   alt,duration=grad(A,b,radius)
   commit(name+'pgd'+idx,2.,zero,alt-W,duration)
 print('ok',name,n,len(A),flush=True)
assert pin(cfg['adapter'],sha(source))==source
with (folder/'timing.npz').open('xb')as f:
 np.savez(f,weights=weights,z=scores,names=names,y=Y.numpy(),day=day.numpy(),summary=json.dumps(summary))
print('restored',len(names),sha(source))
