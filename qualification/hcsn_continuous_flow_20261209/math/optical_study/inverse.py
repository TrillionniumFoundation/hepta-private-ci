"""R18. No gradient graph, only conditional solves and finite candidate selection."""
def hmap(x,P):
    d=x.square().sum(1)[:,None]+P.square().sum(-1).unsqueeze(-2)-2*(x@P.transpose(-1,-2))
    return (-d/16.).exp()
def prof(x,P,t):
    h=hmap(x,P)
    m=h.mean(-2,keepdim=True)
    s=h.std(-2,unbiased=False,keepdim=True)
    z=(h-m)/s
    zt=z.transpose(-1,-2)
    W=torch.linalg.solve(zt@z+.001*len(x)*torch.eye(50,device=device),zt@t)
    f=(z@W-t).square().sum((-2,-1))/len(x)+.001*W.square().sum((-2,-1))
    return P,h,z,m,s,W,f
def trial(X,Y,index,seed,flip):
    keep=np.ones(len(X),bool);keep[index]=False
    x,y,xv,yv=[torch.as_tensor(a,device=device) for a in [X[keep],Y[keep],X[index],Y[index]]]
    t=2.*torch.nn.functional.one_hot(y,num_classes=10)-1.
    c=t.mean(0);t-=c
    start=clock()
    raw=centers(X[keep],Y[keep],seed)
    p=torch.as_tensor(raw,device=device)
    initial=prof(x,p,t)
    setup=clock()-start
    models={};choices={}
    def record(tag,state,ns):
        P,h,z,m,s,W,f=state
        pred=(((hmap(xv,P)-m)/s)@W+c).argmax(1)
        models[tag]=[int((pred==yv).sum()),int(ns),float(f),sha(pred.cpu().numpy().astype('u1').tobytes())]
    record('direct',initial,setup)
    for tag in (arms[::-1] if flip else arms):
        start=clock()
        step=torch.tensor([1.,.5,.25,.125,.0625],device=device)[:,None,None]
        eye=torch.eye(64,device=device)*(.01*len(x))
        xc=x-x.mean(0)
        weighted=tag.endswith('Weighted')
        if not weighted:
            matrix=torch.linalg.solve(xc.T@xc+eye,xc.T)
        prev=initial
        picked=[]
        lapse=setup
        for it in range(1,21):
            P,h,z,m,s,W,f=prev
            residual=t-z@W
            if tag.startswith('global'):
                delta=residual@torch.linalg.solve(W.T@W+.01*torch.eye(10,device=device),W.T)
            else:
                delta=(residual@W.T)/(W.square().sum(1)+.01)
            delta=delta-delta.mean(0)-z*(z*delta).mean(0)
            target=(s*delta/h).asinh().clamp(-1.,1.)
            if weighted:
                u=(h/m).T
                xm=(u@x)/len(x)
                v=u[:,:,None]*x
                M=x.T@v-len(x)*xm[:,:,None]*xm[:,None,:]
                q=(u*target.T)@x-(u*target.T).sum(1,keepdim=True)*xm
                dp=8.*torch.linalg.solve(M+eye,q.unsqueeze(-1)).squeeze(-1)
            else:dp=8.*(matrix@target).T
            batch=prof(x,(P+step*dp).clamp(-1.,1.),t)
            cost=torch.cat([f.view(1),batch[-1]])
            j=int(cost.argmin())
            if j:prev=tuple(b[j-1] for b in batch)
            picked.append(j)
            if it in [1,5,20]:
                lapse+=clock()-start
                record(tag+str(it),prev,lapse)
                start=clock()
        choices[tag]=picked
        assert models[tag+'20'][2]<=models[tag+'5'][2]<=models[tag+'1'][2]<=models['direct'][2]
    return dict(seed=seed,start=int(index[0]),n=len(index),init_ns=setup,center_sha=sha(raw.tobytes()),models=models,choices=choices)

