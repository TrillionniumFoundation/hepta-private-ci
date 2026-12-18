    fallbacks={}
    for tag in (arms[::-1] if flip else arms):
        start=clock()
        step=torch.tensor([4.,1.,.25,.0625],device=device)[:,None,None]
        eye=torch.eye(64,device=device)*(.01*len(x))
        if tag=='label':
            indicator=(y[:,None]==torch.arange(50,device=device)//5).double()
            wanted=(indicator-indicator.mean(0))/indicator.std(0,unbiased=False)
        prev=initial
        picked=[]
        counts=torch.zeros(4,device=device,dtype=torch.long)
        lapse=setup
        for it in range(1,51):
            P,h,z,m,s,W,f=prev
            if tag=='label':
                delta=wanted
            else:
                delta=((t-z@W)@W.T)/(W.square().sum(1)+.01)
            delta=delta-delta.mean(0)-z*(z*delta).mean(0)
            q=s*delta/h
            target=q.asinh().clamp(-1.,1.)
            if tag=='response':u=h
            elif tag=='square':u=h.square()
            else:u=h.square()*torch.where(q==0,1.,q/target)
            u=(u/u.mean(0)).T
            xm=(u@x)/len(x)
            M=x.T@(u[:,:,None]*x)-len(x)*xm[:,:,None]*xm[:,None,:]+eye
            rhs=(u*target.T)@x-(u*target.T).sum(1,keepdim=True)*xm
            dp=8.*torch.linalg.solve(M,rhs.unsqueeze(-1)).squeeze(-1)
            new=(P+step*dp).clamp(-1.,1.)
            reject=((new-P)*rhs).sum(2)<=0.
            diagonal=(P+step*8.*rhs/M.diagonal(dim1=-2,dim2=-1)).clamp(-1.,1.)
            points=torch.where(reject.unsqueeze(-1),diagonal,new)
            counts+=reject.sum(1)
            batch=prof(x,points,t)
            cost=torch.cat([f.view(1),batch[-1]])
            j=int(cost.argmin())
            if j:prev=tuple(b[j-1] for b in batch)
            picked.append(j)
            if it in [1,5,20,50]:
                lapse+=clock()-start
                record(tag+str(it),prev,lapse)
                start=clock()
        choices[tag]=picked
        fallbacks[tag]=counts.tolist()
        assert models[tag+'50'][2]<=models[tag+'20'][2]<=models[tag+'5'][2]<=models[tag+'1'][2]<=models['direct'][2]
    return dict(seed=seed,start=int(index[0]),n=len(index),init_ns=setup,center_sha=sha(raw.tobytes()),models=models,choices=choices,fallbacks=fallbacks)
