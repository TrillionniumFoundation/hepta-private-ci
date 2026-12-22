def layer(x,p):
    return (-4.*(x[:,None,:]-p[None,:,:]).square().mean(-1)).exp()
def features(x,p,physical=False):
    a=layer(x,p)
    if physical:a=transmit(a)
    m=a.mean(0);s=a.std(0,unbiased=False)
    return (a-m)/s,m,s
def exact(Z,t):
    return torch.linalg.solve(Z.T@Z+.001*len(Z)*torch.eye(50,device=device),Z.T@t)
def criterion(Z,W,t):
    return (Z@W-t).square().sum()/len(t)+.001*W.square().sum()
def trial(X,Y,index,seed,flip):
    keep=np.ones(len(X),bool);keep[index]=False
    x,y,xv,yv=[torch.as_tensor(a,device=device) for a in [X[keep],Y[keep],X[index],Y[index]]]
    t=2.*torch.nn.functional.one_hot(y,num_classes=10)-1.
    c=t.mean(0);t-=c
    start=clock()
    raw=centers(X[keep],Y[keep],seed)
    p=torch.as_tensor(raw,device=device)
    setup=clock()-start
    def solve(a):
        z,_,_=features(x,a)
        return exact(z,t)
    start=clock()
    w0=solve(p)
    single=clock()-start
    with torch.enable_grad():
        grads=[];check=[]
        for phys,through in [(False,False),(True,False),(True,True)]:
            var=p.detach().clone().requires_grad_(True)
            Z=features(x,var,phys)[0]
            rd=exact(Z,t) if through else w0
            cost=criterion(Z,rd,t)
            grads.append(torch.autograd.grad(cost,var)[0].detach())
            check.append(float(cost.detach()))
        errors=[float(abs(g-grads[0]).max()) for g in grads[1:]]
        assert max(errors)<1e-9 and max(check)-min(check)<1e-10
    models={}
    def record(tag,b,d,ns):
        with torch.no_grad():
            Z,m,s=features(x,b)
            loss=float(criterion(Z,d,t))
            assert math.isfinite(loss)
            pred=(((layer(xv,b)-m)/s)@d+c).argmax(1)
            if tag!='direct':delta=int((pred!=pred0).sum())
            else:delta=0
            models[tag]=[int((pred==yv).sum()),setup+ns,loss,delta,sha(pred.cpu().numpy().astype('u1').tobytes())]
            return pred
    pred0=record('direct',p,w0,single)
    for tag in (arms[::-1] if flip else arms):
        start=clock()
        P=p.detach().clone().requires_grad_(tag!='head')
        W=(w0.clone() if tag=='warm' else torch.zeros_like(w0)).requires_grad_(tag!='project')
        group=[]
        if tag!='head':group.append(dict(params=[P],lr=.01))
        if tag!='project':group.append(dict(params=[W],lr=.002))
        opt=torch.optim.Adam(group)
        fixed=features(x,p)[0] if tag=='head' else None
        elapsed=single if tag=='warm' else 0
        for i in range(1,201):
            opt.zero_grad(set_to_none=True)
            Z=fixed if tag=='head' else features(x,P)[0]
            if tag=='project':
                with torch.no_grad():W=exact(Z,t)
            criterion(Z,W,t).backward()
            opt.step()
            if tag!='head':
                with torch.no_grad():P.clamp_(-1.,1.)
            if i in [10,50,200]:
                elapsed+=clock()-start
                charge=0
                if tag=='project':
                    final=clock()
                    with torch.no_grad():W=solve(P)
                    charge=clock()-final
                record(tag+str(i),P,W,elapsed+charge)
                start=clock()
    assert all(v[2]>=models['direct'][2]-1e-10 for a,v in models.items() if a.startswith('head'))
    return dict(seed=seed,start=int(index[0]),n=len(index),center_ns=setup,center_sha=sha(raw.tobytes()),models=models,
                derivative_error=errors,objective_error=max(check)-min(check))
