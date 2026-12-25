"""R11. The group mask uses double contact, including its zero extension."""
def tail(t):
    q=-torch.expm1(-.15*t.clamp(0.,1.))
    return q.square()*(6.-4.*q+q.square())/3.
def unit(t):
    q=tail(t)
    return q/(q+tail(1.-t))
def support(scores,pair,delta):
    i,j=pair
    other=[k for k in range(10) if k not in pair]
    diff=scores[:,[i,j],None]-scores[:,None,other]
    u=unit(diff/.05).prod(-1)
    b=1.-(1.-u).prod(-1)
    e=delta-scores[:,i]+scores[:,j]
    a=torch.sqrt(e.square()+1e-8)
    return .5*b*(a+e),.5*b*(a-e)
def matching(s,y):
    # Training-only matching. Ties are broken by the smallest index.
    a=torch.stack([s[y==i].mean(0) for i in range(10)]).cpu().numpy()
    free=list(range(10));g=[]
    while free:
        i,j=max(((i,j) for i in free for j in free if i<j),key=lambda ij:a[ij[0],ij[1]]+a[ij[1],ij[0]])
        g.append([i,j]);free.remove(i);free.remove(j)
    return g
def eval_group(arm,X,Y,old,incoming,idx,seed):
    x,y,xv,yv=[torch.as_tensor(z,device=device) for z in (X[old],Y[old],X[idx],Y[idx])]
    P=classbank(X[old],Y[old],seed,range(10))
    H,Hv=design(arm,x,P),design(arm,xv,P)
    W,c=ridge(H,2.*torch.nn.functional.one_hot(y,num_classes=10)-1.)
    v=Hv@W+c
    pred=v.argmax(1)
    groups=[[[i,i+1] for i in range(0,10,2)],matching(H@W+c,y)]
    rec=[int(idx[0]),seed,arm,int((yv==pred).sum()),int((v.topk(2).values[:,0]==v.topk(2).values[:,1]).sum())]
    for pairs in groups:
        lut=torch.zeros(10,dtype=torch.long,device=device)
        for g,pair in enumerate(pairs):lut[pair]=g
        inside=int(((pred!=yv)&(lut[pred]==lut[yv])).sum())
        states=[v.clone() for _ in range(4)]
        records=[]
        for pair in pairs:
            i,j=pair
            a=old[np.isin(Y[old],pair)]
            both=np.r_[a,incoming[np.isin(Y[incoming],pair)]]
            updated=P.clone()
            for k in pair:
                updated[5*k:5*k+5]=classbank(X[both],Y[both],seed,[k])
            outcomes=[]
            routed=(pred==i)|(pred==j)
            other=(yv!=i)&(yv!=j)
            for mode,cur in enumerate(states):
                sel=a if mode==0 else both
                p=P if mode<2 else updated
                train=design(arm,torch.as_tensor(X[sel],device=device),p)
                target=torch.as_tensor(np.where(Y[sel]==i,1.,-1.)[:,None],device=device)
                w,m=ridge(train,target)
                z=(design(arm,xv,p)@w+m)[:,0]
                previous=cur.argmax(1)
                saved=cur.clone()
                if mode==3:
                    cur[:,i]=z
                    cur[:,j]=-z
                else:
                    di,dj=support(v,pair,2.*z)
                    cur[:,i]+=di
                    cur[:,j]+=dj
                nex=cur.argmax(1)
                lost=(previous==yv)&(nex!=yv)
                gain=(previous!=yv)&(nex==yv)
                out=[int((nex==yv).sum()),int(lost.sum()),int(gain.sum()),int((lost&other).sum()),int((gain&other).sum()),
                     int(((nex!=previous)&other).sum()),int((lut[nex]!=lut[pred]).sum())]
                if mode<3:
                    assert out[3]==out[4]==out[6]==0
                    assert torch.equal(cur[~routed],saved[~routed])
                outcomes.append(out)
            records.append(outcomes)
        rec.append([pairs,inside,records])
    return rec
def run(res):
    global device,table
    torch.set_num_threads(1);torch.set_default_dtype(torch.float64)
    device='cuda' if torch.cuda.is_available() else 'cpu'
    X,Y=load_digits(return_X_y=True);Y=Y.astype(np.int64)
    h=sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())
    assert h=='87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826'
    X=X/8.-1.
    table,err=tbl()
    res.update(hardware=torch.cuda.get_device_name() if device=='cuda' else 'cpu',root_error=err,input_sha=h)
    for seed in (271,577,911):
        for idx in np.array_split(np.arange(len(X)),5):
            ids=np.setdiff1d(np.arange(len(X)),idx)
            incoming=ids[::5]
            old=ids[np.arange(len(ids))%5!=0]
            for arm in ('RBF','CountExact','SmoothExact'):
                res['folds'].append(eval_group(arm,X,Y,old,incoming,idx,seed))
    res['passed']=len(res['folds'])==45
if __name__=='__main__':
    result=dict(schema='hepta.optical.r11',torch=str(torch.__version__),passed=False,folds=[])
    try:
        with threadpool_limits(1):run(result)
    except Exception:
        result['error']=traceback.format_exc()[-1400:]
    Path('image_r11.json').write_text(json.dumps(result,allow_nan=False,separators=(',',':')))
    print(result['passed'])
