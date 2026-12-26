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

 # Finite sufficient conditions, using the center class when abstaining.
 def constraints(f,delta,guard_margin,signs):
  # For each visited state one action is required. When either right is possible,
  # protect both contexts. Store the minimum logit contrast against each competitor.
  lk=gains(delta);G=np.full((f,7),-np.inf)
  for i,s in enumerate(signs[:f]):
   a=int(labels[i])
   for r in [0,1]:
    for j in (range(2) if s==0 else [0 if s==1 else 1]):
     coef=lk[i,r,j]*(1 if s else -1)-guard_margin
     assert coef[a]>0
     bad=np.where(coef<0)[0]
     if len(bad):G[i,bad]=np.maximum(G[i,bad],np.log(-coef[bad]*len(bad)/coef[a]))
  i,j=np.where(np.isfinite(G));assert (labels[i]!=j).all()
  A=h[i,labels[i]]-h[i,j];return A,G[i,j]
 # Minimum Euclidean row norm in a polyhedron, origin = current effective row.
 def active(A,b,limit=1250):
  s=norm(A,axis=1);a=A/s[:,None];v=b/s
  J=[];lam=np.zeros(0);x=np.zeros(a.shape[1]);eps=1e-12
  for step in range(limit):
   viol=v-a@x
   if viol.max()<1.e-7:
    return x,step,float(viol.max()),J,lam/s[J]
   j=int(viol.argmax())
   if j in J:
    return x,step,float(viol.max()),J,lam/s[J]
   J.append(j);lam=np.r_[lam,0]
   while J:
    z=a[J];G=z@z.T
    candidate=np.linalg.solve(G+np.eye(len(J))*eps,v[J])
    if candidate.min()>0:lam=candidate;break
    drop=np.flatnonzero(candidate<=0);old=lam[drop];neg=candidate[drop]
    alpha=old/np.maximum(1.e-25,old-neg)
    idx=alpha.argmin();lam+=float(alpha[idx])*(candidate-lam)
    lam=np.delete(lam,drop[idx]);J.pop(drop[idx])
   x=lam@a[J]
  return x,step,float(viol.max()),J,lam/s[J]
 baseline=base+get(origin,p3).reshape(-1)

 # Reallocate exponential competitors. A normalized quota vector per condition.
 def linear(f,Dc,Wcur,scale0):
  # Sufficient Jensen bound for favorable terms, exact budgets for unfavorable.
  F=np.concatenate([np.where(y[:f]==0,-1,1)]);l=[];b=[];targets=[];pre=[]
  for i,sg in enumerate(y[:f]):
   r=2-int(i>0 and (idx[i-1]//4==idx[i]//4) and y[i-1]!=0)
   # The fixed witness has one exercise per day. Use actual remaining right.
   if i==0 or idx[i-1]//4!=idx[i]//4:left=2
   r=left;left-=abs(sg)
   z=h[i]@Wcur;z-=z.max()
   for j in (range(2) if sg==0 else [0 if sg==1 else 1]):
    c=Dc[i,r-1,j]*(1 if sg else -1)-.001
    bad=np.where(c<0)[0];good=np.where(c>0)[0]
    if len(bad)==0:continue
    assert len(good)>0
    num=np.log(c[good])+z[good];num-=num.max()
    den=np.log(-c[bad])+z[bad];den-=den.max()
    pi=np.exp(np.maximum(-80,num));pi/=pi.sum()
    tau=np.exp(np.maximum(-80,den));tau/=tau.sum()
    pi=(1-scale0)*pi+scale0*(good==labels[i])
    tau=(1-scale0)*tau+scale0/len(tau)
    assert abs(pi.sum()-1)<1.e-10 and abs(tau.sum()-1)<1.e-10
    off=(pi@(np.log(c[good])-np.log(np.maximum(pi,1.e-250))))
    l.extend(pi@h[i,good]-h[i,bad]);b.extend(np.log(-c[bad])-np.log(tau)-off)
  return np.array(l),np.array(b)
 for f in [365,399]:
  t1=st();col=baseline.copy()
  for step in range(15):
   # Reset, then sharpen sufficient linear constraints without using labels outside the fitting block.
   L,b=linear(f,gains(.025),col,1. if step==0 else 0.)
   shift=b-L@baseline
   dx,n,res,J,dual=active(L,shift)
   z=dx+baseline
   lb=2*dual@shift[J]-norm(dual@L[J])**2
   if (L@z-b).min()<-1.e-8:
    # Correct active equalities by directed QR refinement rather than using a lower bound as an upper bound.
    cand=z.copy()
    for t0 in range(10):
     violation=b-L@cand
     if np.max(violation)<=-2.e-8:break
     active_set=np.where(violation>-3.e-8)[0]
     cand+=np.linalg.lstsq(L[active_set],violation[active_set]+4.e-8,rcond=1.e-10)[0]
    z=cand
   col=z;gap=(L@col-b).min()
   print('step',f,step,len(J),round(norm(col),5),round(gap,7),flush=True)
   record(col,f,len(J),'quota'+str(step),0,st()-t1)
   allsol[-1].update(feas=float(gap),upper=float(norm(col-baseline)),lower=float(np.sqrt(max(lb,0))),steps=n)
 assert pin(cfg['latest']['path'],sha(source))==source and encode(origin)==source
 doc=dict(meta=json.dumps(allsol),score=np.asarray(actuals,dtype='<f4'),target=y,column=np.array(directions))
 buff=io.BytesIO();np.savez_compressed(buff,**doc);data=buff.getvalue()
 save('surgery3.npz',data)
 print('result',sha(data),len(data),flush=True)
 for d in allsol:print(d['name'],d['f'],d['rank'],round(d['norm'],4),round(d['err'],7),d['trerr'],d['teerr'],d['nz'])
surgery()
