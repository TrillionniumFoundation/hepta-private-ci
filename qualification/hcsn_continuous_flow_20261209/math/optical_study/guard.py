"""Guarded full refits with a changing hidden design. Assemble with build_guard.py."""
def basis3(arm,p,x,m,s):
    h=(design(arm,x,p)-m)/s
    return torch.cat([h,torch.ones((len(h),1),device=device)],dim=1)
def infer(arm,state,x):
    p,m,s,w=state
    return basis3(arm,p,x,m,s)@w
def problem(arm,X,Y,seed,active):
    raw=X[active];lab=Y[active]
    p=classbank(raw,lab,seed,range(10))
    x=torch.as_tensor(raw,device=device)
    t=2.*torch.nn.functional.one_hot(torch.as_tensor(lab,device=device),num_classes=10)-1.
    H=design(arm,x,p)
    m=H.mean(0);s=H.std(0,unbiased=False)
    Z=torch.cat([(H-m)/s,torch.ones((len(x),1),device=device)],dim=1)
    G=Z.T@Z
    G.diagonal()[:-1].add_(len(x)*.001)
    b=Z.T@t
    w=torch.linalg.solve(G,b)
    return (p,m,s,w),G,b
def guard_trial(X,Y,idx,seed,arm):
    keep=np.ones(len(Y),bool);keep[idx]=False
    ids=np.flatnonzero(keep)
    incoming=ids[::5]
    old=ids[np.arange(len(ids))%5!=0]
    split=[old[Y[old]==k] for k in range(10)]
    anchors=np.concatenate([v[:2] for v in split])
    probe=np.concatenate([v[2:12] for v in split])
    init=np.sort(np.concatenate([v[12:] for v in split]))
    assert len(set(np.concatenate([anchors,probe,init,incoming,idx])))==len(Y)
    xp=torch.as_tensor(X[probe],device=device)
    yp=torch.as_tensor(Y[probe],device=device)
    tp=2.*torch.nn.functional.one_hot(yp,num_classes=10)-1.
    xv=torch.as_tensor(X[idx],device=device)
    yv=torch.as_tensor(Y[idx],device=device)
    net=problem(arm,X,Y,seed,init)[0]
    state=[net]*4
    hit=infer(arm,net,xv).argmax(1)==yv
    prev=[hit]*4
    r=[int(hit.sum())]
    er=0.;station=0.;errors=0
    active=init
    for c in range(0,10,2):
        active=np.r_[active,incoming[Y[incoming]//2==c//2]]
        p,G,b=problem(arm,X,Y,seed,active)
        key=anchors[Y[anchors]//2!=c//2]
        xa=torch.as_tensor(X[key],device=device)
        A=basis3(arm,*[p[0],xa,p[1],p[2]])
        L=torch.linalg.solve(G,A.T)
        M=A@L
        unaffected=yp//2!=c//2
        row=[]
        for j,current in enumerate(state):
            if j<2:candidate=p
            else:
                target=infer(arm,current,xa)
                lam=torch.linalg.solve(M,target-A@p[3])
                W=p[3]+L@lam
                er=max(er,float(torch.max(abs(A@W-target))))
                station=max(station,float(torch.max(abs(G@W-b-A.T@lam))))
                errors+=int(((A@W).argmax(1)!=target.argmax(1)).sum())
                candidate=(*p[:3],W)
            before=infer(arm,current,xp)
            after=infer(arm,candidate,xp)
            k0=before.argmax(1)==yp;k1=after.argmax(1)==yp
            accept=bool(j%2==0 or ((k1.sum()>=k0.sum()) and
                    (k1[unaffected].sum()>=k0[unaffected].sum()) and
                    ((after-tp).square().sum()<(before-tp).square().sum())))
            if accept:state[j]=candidate
            # Outer truth is touched here for diagnostics only.
            proposed=infer(arm,candidate,xv).argmax(1)==yv
            present=proposed if accept else prev[j]
            mask=yv//2!=c//2
            row.append([int(accept),int(present.sum()),int((mask&prev[j]&~present).sum()),int((mask&~prev[j]&present).sum()),
                        int(proposed.sum()-prev[j].sum()),int(k1.sum()-k0.sum())])
            prev[j]=present
        r.append(row)
    assert er<1e-8 and station<1e-8,(er,station)
    return [int(idx[0]),seed,arm,r,er,station,errors]
def run_guard(res):
    global table,device
    device='cuda' if torch.cuda.is_available() else 'cpu'
    torch.set_num_threads(1);torch.set_default_dtype(torch.float64)
    X,Y=load_digits(return_X_y=True);Y=Y.astype(np.int64)
    h=sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())
    assert h=='87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826'
    X=X/8.-1.
    table,err=tbl()
    res.update(hardware=torch.cuda.get_device_name() if device=='cuda' else 'cpu',root_error=err,input_sha=h)
    for seed in (271,577,911):
        for idx in np.array_split(np.arange(len(X)),5):
            for arm in ('RBF','CountExact','SmoothExact'):
                res['folds'].append(guard_trial(X,Y,idx,seed,arm))
    res['passed']=len(res['folds'])==45
if __name__=='__main__':
    result=dict(schema='hepta.optical.r10',torch=str(torch.__version__),passed=False,folds=[])
    try:
        with threadpool_limits(1):run_guard(result)
    except Exception:
        result['error']=traceback.format_exc()[-1400:]
    Path('image_r10.json').write_text(json.dumps(result,allow_nan=False))
    print(result['passed'])
