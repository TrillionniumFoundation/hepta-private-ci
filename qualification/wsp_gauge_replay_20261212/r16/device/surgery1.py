# Append to the common checkpoint reader as explained in README.md.
def surgery():
 facts=cfg['facts']
 assert np.array_equal([keep[i]['anchor_ms'] for i in ix],facts['anchors'])
 h=H.double().numpy()
 m=np.array(facts['M']);idx=np.array(facts['A_ix']);cost=np.array(facts['A_cost'])+.1;v=np.array(facts['V'])[idx%4]*15/16
 y=np.array(facts['target']);labels=3+3*y;B=origin[p3+'B'].double().item()
 base=w['scorer.3.weight'].double().flatten().numpy()
 assert len(labels)==399 and np.count_nonzero(y)==10
 def gains(delta):
  law=np.r_[facts['alpha'],facts['beta']];law[0]+=delta;law[2]-=delta
  Q=np.stack([np.clip(sign*m-cost[:,None,None]+v[:,:2,None],-4,4)-v[:,1:,None]for sign in (1,-1)],2)
  return law[0]*Q+(Q@law[1:])[...,None]
 def evaluate(z0,D=gains(.025)):
  p=z0-z0.max(1,keepdims=True);p=np.exp(p);p/=p.sum(1,keepdims=True)
  G=(D*p[:,None,None,:]).sum(3)
  scores=np.concatenate([np.zeros(G.shape[:2]+(1,)),G],2)
  lut=np.zeros((456,2),int);lut[idx]=np.array([0,1,-1])[scores.argmax(2)]
  a=np.zeros(len(lut),int);r=2
  for i,l in enumerate(lut):
   if i%4==0:r=2
   a[i]=l[r-1] if r else 0;r-=abs(a[i])
  return a[idx]
 assert np.array_equal(evaluate(np.eye(7)[labels]*15),y)
 def ref(f):
  return h[:f]-h[:f].mean(1,keepdims=True)
 allsol=[];actuals=[];directions=[]
 def record(column,f,r,name,marg,tm):
  q=dict(origin);q[p3+'A']=torch.from_numpy(((column-base)/B)[None,:]).float();raw=encode(q)
  with tempfile.TemporaryFile(dir=str(D))as fh:
   fh.write(raw);fh.flush();fh.seek(0);q=load(fh.read());assert all(torch.equal(q[k],origin[k])for k in origin if k!=p3+'A')
   z=rowfn(H,q).detach().double().numpy()
   fh.seek(0);fh.write(source);fh.flush();fh.seek(0);assert fh.read()==source
  exact=(ref(len(h))@column)
  err=np.max(abs(z-z.mean(1,keepdims=True)-exact));a=evaluate(z)
  allsol.append(dict(name=name,f=f,rank=r,gap=marg,seconds=tm,norm=norm(column),new=sha(raw),err=err,trerr=int(sum(a[:f]!=y[:f])),teerr=int(sum(a[f:]!=y[f:])),nz=int(sum(a!=0))))
  actuals.append(z);directions.append(column)
 def direct(A):
  # Projection onto a finite polytope. Solve the active equalities, prune negative multipliers.
  chosen=[];seen=set();m=len(A)
  for step in range(460):
   indices=np.array(chosen,dtype=int)
   if chosen:
    mat=A[indices];u=np.linalg.solve(mat@mat.T+1e-11*np.eye(len(mat)),np.ones(len(mat)))
    x=mat.T@u
    if np.min(u)<-1.e-7:
     rm=np.argsort(u)[:min(8,max(1,int(np.sum(u<-1e-7)/3)))]
     chosen=np.delete(indices,rm).tolist();continue
   else:x=np.zeros(A.shape[1])
   val=A@x
   if val.min()>0.99999:return x/val.min(),step
   items=[j for j in val.argsort()[:12]if j not in chosen and val[j]<.99999]
   if not items:return None,step
   chosen+=items[:(6 if step<30 else 1)]
   ident=tuple(sorted(chosen))
   if ident in seen or len(chosen)>A.shape[1]+4:return None,step
   seen.add(ident)
  return None,step
 for f in [365,399]:
  st0=st();U,S,V=np.linalg.svd(ref(f).reshape(-1,768),full_matrices=False)
  yh=labels[:f]
  Other=np.array([np.delete(np.arange(7),c)for c in yh]);I=np.arange(f)
  for r in [48,80,112,144,176,208,248,320]:
   t1=st()
   x=U[:,:r].reshape(f,7,r)
   A=(x[I,yh,None,:]-x[I[:,None],Other]).reshape(-1,r).copy()
   xc,n=direct(A)
   print('rank',f,r,n,xc is not None,flush=True)
   if xc is not None:
    u=(xc/S[:r])@V[:r]
    for gap in [4.,6.,10.]:
     col=u*gap;record(col,f,r,'project',gap,st()-t1)
   if r in [80,144,208]:
    t1=st();X0=torch.tensor(x.copy(),dtype=torch.float64);target=torch.from_numpy(yh)
    zt=torch.zeros(r,dtype=torch.float64,requires_grad=True)
    optimizer=torch.optim.Adam([zt],lr=2.)
    for j in range(768):
     optimizer.zero_grad();err=F.cross_entropy(X0@zt,target);err.backward();optimizer.step()
     if j in [63,255,767]:
      a=zt.detach().numpy();record((a/S[:r])@V[:r],f,r,'Adam'+str(j+1),0,st()-t1)
  guard()
  print('done',f,len(allsol),round(st()-st0,3),flush=True)
 assert pin(cfg['latest']['path'],sha(source))==source and encode(origin)==source
 doc=dict(meta=json.dumps(allsol),score=np.asarray(actuals,dtype='<f4'),target=y,column=np.array(directions))
 buff=io.BytesIO();np.savez_compressed(buff,**doc);data=buff.getvalue()
 save('surgery1.npz',data)
 print('result',sha(data),len(data),flush=True)
 for d in allsol:
  print(d['name'],d['f'],d['rank'],d['gap'],round(d['norm'],3),round(d['err'],6),d['trerr'],d['teerr'],d['nz'])
surgery()
