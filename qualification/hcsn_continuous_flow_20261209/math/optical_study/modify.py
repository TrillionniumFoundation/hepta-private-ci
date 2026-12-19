"""Incremental R9 extension. Assemble with build_edit.py."""
def classbank(raw,y,seed,groups):
    out=[]
    for c in groups:
        d=raw[y==c]
        rng=np.random.default_rng(seed*1000+c)
        proto=d[rng.choice(len(d),5,replace=False)].copy()
        for _ in range(8):
            k=cdist(d,proto,'sqeuclidean').argmin(1)
            for j in range(5):
                sample=d[k==j]
                if len(sample):proto[j]=sample.mean(0)
        out.append(proto)
    return torch.as_tensor(np.vstack(out),device=device)
def snapshot(arm,x,raw,y,t,seed,state=None,start=None):
    before=clock()
    if state is None:
        p=classbank(raw,y,seed,range(10))
        H=design(arm,x,p)
    else:
        old,cache=state[:2]
        if start is None:
            p=old
            H=torch.cat((cache,design(arm,x[len(cache):],p)),0)
        else:
            p=old.clone()
            lo=5*start
            cols=slice(lo,lo+10)
            p[cols]=classbank(raw,y,seed,[start,start+1])
            H=cache.clone()
            H[:,cols]=design(arm,x[:len(cache)],p[cols])
            H=torch.cat((H,design(arm,x[len(cache):],p)),0)
    w,b=ridge(H,t)
    ns=clock()-before
    return p,H,w,b,ns
def logits(arm,x,state):
    return design(arm,x,state[0])@state[2]+state[3]
def classify(s,y,prev,mask):
    u=s.argmax(1)==y
    return [int(u.sum()),int((prev&(~u)&mask).sum()),int(((~prev)&u&mask).sum())]
def r9trial(X,Y,idx,seed,flip):
    keep=np.ones(len(Y),bool);keep[idx]=False
    ids=np.flatnonzero(keep)
    stream=ids[::5]
    ordered=[ids[np.arange(len(ids))%5!=0]]
    for c in range(0,10,2):ordered.append(stream[Y[stream]//2==c//2])
    assert np.array_equal(np.sort(np.concatenate(ordered)),ids)
    xv=torch.as_tensor(X[idx],device=device)
    yv=torch.as_tensor(Y[idx],device=device)
    torch.manual_seed(seed)
    networks=['RBF','CountExact','SmoothExact']
    res=dict(start=int(idx[0]),seed=int(seed),n=len(idx),rows=[],initial={})
    old={};frozen={};fixed={};prev={}
    for step in range(6):
        current=np.concatenate(ordered[:step+1])
        raw=X[current];labels=Y[current]
        x=torch.as_tensor(raw,device=device);y=torch.as_tensor(labels,device=device)
        t=2.*torch.nn.functional.one_hot(y,num_classes=10)-1.
        k=2*(step-1)
        mask=(yv!=k)&(yv!=k+1)
        line=[len(current),int(mask.sum())]
        t0=clock()
        if step==0:
            model=torch.nn.Sequential(torch.nn.Linear(64,49),torch.nn.Tanh(),torch.nn.Linear(49,10)).to(device)
            opt=torch.optim.Adam(model.parameters(),lr=.01)
        for _ in range(10 if step else 200):
            opt.zero_grad(set_to_none=True)
            loss=torch.nn.functional.cross_entropy(model(x),y)
            loss.backward()
            opt.step()
        elapsed=clock()-t0
        s=model(xv).detach()
        if step:line.append([elapsed]+classify(s,yv,prev['bp'],mask))
        else:res['initial']['bp']=[elapsed,int((s.argmax(1)==yv).sum())]
        prev['bp']=s.argmax(1)==yv
        for arm in networks:
            if step==0:
                old[arm]=fixed[arm]=snapshot(arm,x,raw,labels,t,seed)
                f=logits(arm,xv,old[arm])
                frozen[arm]=f.argmax(1)==yv
                prev[arm]=prev[arm+'H']=frozen[arm]
                res['initial'][arm]=[old[arm][-1],int(frozen[arm].sum())]
            else:
                if (step+flip)%2:
                    update=snapshot(arm,x,raw,labels,t,seed,old[arm],k)
                    full=snapshot(arm,x,raw,labels,t,seed)
                else:
                    full=snapshot(arm,x,raw,labels,t,seed)
                    update=snapshot(arm,x,raw,labels,t,seed,old[arm],k)
                head=snapshot(arm,x,raw,labels,t,seed,fixed[arm])
                f,g,h=(logits(arm,xv,r) for r in [update,full,head])
                err=[float(abs(a-b).max()) for a,b in zip(update[:4]+(f,),full[:4]+(g,))]
                assert all(v<1e-8 for v in err) and torch.equal(f.argmax(1),g.argmax(1)),err
                line.append([update[-1],full[-1],head[-1],*classify(f,yv,prev[arm],mask),*classify(h,yv,prev[arm+'H'],mask),max(err),sha(f.argmax(1).cpu().numpy().astype('u1').tobytes())])
                prev[arm]=f.argmax(1)==yv
                prev[arm+'H']=h.argmax(1)==yv
                old[arm]=update
                fixed[arm]=head
        if step:res['rows'].append(line)
    return res
def r9run(r):
    global table,device
    device='cuda' if torch.cuda.is_available() else 'cpu'
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    r.update(device=device,hardware=torch.cuda.get_device_name() if device=='cuda' else 'cpu')
    X,Y=load_digits(return_X_y=True)
    Y=Y.astype(np.int64)
    h=sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())
    assert h=='87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826'
    X=X/8.-1.
    t0=clock()
    table,err=tbl()
    r.update(setup_ns=clock()-t0,root_error=err,input_sha=h)
    idx=np.array_split(np.arange(len(X)),5)
    r9trial(X,Y,idx[0],347,0)
    for j,seed in enumerate((271,577,911)):
        for k,fold in enumerate(idx):
            r['folds'].append(r9trial(X,Y,fold,seed,k+j))
    r['passed']=len(r['folds'])==15
if __name__=='__main__':
    result=dict(schema='hepta.optical.r9',torch=str(torch.__version__),passed=False,folds=[])
    try:
        with threadpool_limits(1):r9run(result)
    except Exception:
        result['error']=traceback.format_exc()[-1400:]
    Path('image_r9.json').write_text(json.dumps(result,allow_nan=False))
    print(result['passed'])
