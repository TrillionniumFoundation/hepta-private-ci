from scipy.optimize import nnls
def feedback(a):
    beta=-1.-torch.cosh(1.-a).log()
    arc=7.427856749953129
    real=1.9409695228801614
    y=-math.log(math.cosh(.9))
    t=torch.exp(1.5*beta-y)
    x=arc*beta
    g=.008*torch.exp((1.+real)*beta-y)
    j=g*(real*x.cos()-arc*x.sin())
    k=g*(arc*x.cos()+real*x.sin())
    return 3.*(t-j),3.*(1.5*t-(1.+real)*j+arc*k)*torch.tanh(1.-a)
def transmit(h):
    # Cancel the common positive count prefactor analytically.
    lo,hi=1./math.cosh(.8),1./math.cosh(.5)
    a=1.-torch.acosh(1./(lo+(hi-lo)*(.05+.9*h)))
    g0=feedback(torch.tensor(.35,device=device))[0]
    z=((a-.2)/(.5-a)).log()-feedback(a)[0]+g0
    u=.2+.3*z.sigmoid()
    for _ in range(4):
        g,s=feedback(u)
        p=(z+g-g0).sigmoid()
        u=u-(u-.2-.3*p)/(1.-.3*p*(1.-p)*s)
    b=1.-torch.acosh(math.e*torch.cosh(1.-u))
    return ((math.e/torch.cosh(1.-b)-lo)/(hi-lo)-.05)/.9
def fitmix(v,c):
    T=(c[:,None]==(torch.arange(50,device=device)//5)).double()
    t=(T-T.mean(0)).flatten()
    m=(v-v.mean(1,keepdim=True)).flatten(1)
    G=(m@m.T/t.numel()+1e-7*torch.eye(8,device=device)).cpu().numpy()
    b=(m@t/t.numel()).cpu().numpy()
    l=np.linalg.cholesky(G)
    w=nnls(l.T,np.linalg.solve(l,b))[0]
    return torch.as_tensor(w/w.sum(),device=device)
def eval_profile(name,x,p,y=None,w=None):
    d=(x[:,None,:]-p[None,:,:]).square().mean(-1)
    if name.endswith('Fit'):
        v=torch.exp(-torch.tensor([.25,.5,1.,2.,4.,8.,16.,32.],device=device)[:,None,None]*d)
        if w is None:w=fitmix(v,y)
        h=(w@v.flatten(1)).reshape_as(d)
    else:
        h=torch.exp(-{'G15':1.5,'G4':4.,'G16':16.,'Wall4':4.}[name]*d)
    return (transmit(h) if name.startswith('Wall') else h),h,w
def trial(X,Y,index,seed,flip):
    fit=np.ones(len(X),bool);fit[index]=False
    raw=X[fit];labels=Y[fit]
    x,y,xv,yv=[torch.as_tensor(v,device=device) for v in [raw,labels,X[index],Y[index]]]
    target=2.*torch.nn.functional.one_hot(y,num_classes=10)-1.
    start=clock()
    P=centers(raw,labels,seed)
    center=clock()-start
    r={};rawscore={};wr={};diff=0.
    for a in (arms[::-1] if flip else arms):
        if a=='MLP':
            for n,used,(w,b,h,c) in trainbp(x,y,seed):
                z=torch.tanh(xv@w.T+b)@h.T+c
                r['MLP'+str(n)]=score(a,used,z,yv)
        else:
            start=clock()
            proto=torch.as_tensor(P,device=device)
            h,orig,mix=eval_profile(a,x,proto,y)
            w,b=ridge(h,target)
            used=clock()-start+center
            v,u,_=eval_profile(a,xv,proto,w=mix)
            z=v@w+b
            rawscore[a]=z
            diff=max(diff,float(abs(v-u).max()),float(abs(h-orig).max()))
            if mix is not None:wr[a]=mix.tolist()
            r[a]=score(a,used,z,yv)
    error=max(float(abs(rawscore[a]-rawscore[b]).max()) for a,b in [('G4','Wall4'),('Fit','WallFit')])
    assert diff<1e-11 and error<1e-9 and wr['Fit']==wr['WallFit']
    return dict(seed=seed,start=int(index[0]),n=len(index),center_ns=center,center_sha=sha(P.tobytes()),models=r,profile_error=diff,score_error=error,weights=wr['Fit'])

