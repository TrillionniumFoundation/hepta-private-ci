"""Selection only on P. Freeze the plan before D is opened."""
from common import *

ALL=np.array(list(itertools.product(range(9),repeat=4)),dtype=int)
SUB=np.array(list(itertools.product(range(2),repeat=4)),dtype=int)


def probabilities(z):
    u=np.exp(z-z.max(1,keepdims=True))
    return u/u.sum(1,keepdims=True)


def gather(features,choices):
    # The lower state does not depend on any upper row. Upper cells do not
    # read one another. The two readout features per row therefore splice exactly.
    n=len(features[0])
    rows=np.tile(choices,(1,2))
    z=features[rows,:,np.arange(8)]
    return z.transpose(0,2,1).reshape(len(rows)*n,8)


def best(features,W,y,choices):
    values=[]
    for j in range(0,len(choices),24):
        batch=gather(features,choices[j:j+24])
        z=logits(batch,W).reshape(-1,len(y),10)
        values.extend(losses(z,y).mean(1))
    k=int(np.argmin(values))
    return choices[k].tolist(),float(values[k])


def first_order(features,W,y):
    z=logits(features[0],W)
    g=probabilities(z)
    g[np.arange(len(y)),y]-=1
    direction=[]
    for j in range(4):
        change=(features[:,:,j,None]-features[0,:,j,None])*W[j]
        change+=(features[:,:,j+4,None]-features[0,:,j+4,None])*W[j+4]
        direction.append(int(np.argmin((change*g).sum((1,2)))))
    choices=np.unique(SUB*np.array(direction),axis=0)
    return best(features,W,y,choices)


def head_gradient(source,f,y):
    # Greedy support on all 90 readout words. Unconstrained damped Newton
    # minimizes the conditional CE over the selected words jointly at each stage.
    X=np.column_stack((f,np.ones(len(y))))
    W=readout(source).copy()
    targets=np.eye(10)[y]
    ids=[]
    def current(w):return float(losses(logits(f,w),y).mean())
    for _ in range(4):
        P=probabilities(logits(f,W))
        g=X.T@(P-targets)/len(y)
        d=(X*X).T@(P*(1-P))/len(y)
        merit=(g*g/(d+1e-12)).ravel()
        merit[ids]=-np.inf
        if merit.max()<1e-20:break
        ids.append(int(merit.argmax()))
        a,b=np.divmod(ids,10)
        for _ in range(16):
            P=probabilities(logits(f,W))
            grad=(X.T@(P-targets)/len(y))[a,b]
            if np.max(abs(grad))<1.e-10:break
            prob=P[:,b]
            cov=prob[:,:,None]*((b[:,None]==b[None,:]).astype(float)-prob[:,None,:])
            H=(X[:,a,None]*X[:,None,a]*cov).mean(0)
            step=np.linalg.solve(H+np.eye(len(ids))*1.e-10,grad)
            v=current(W)
            for k in range(25):
                other=W.copy()
                other[a,b]-=step*2.**(-k)
                if current(other)<v:
                    W=other
                    break
            else:break
    trial=replace(source,np.r_[params(source)[:76],W.ravel()])
    assert sum(params(source)!=params(trial))<=4
    return trial,ids


def selected(exe,model,y,x,family,features,gradient):
    W=readout(model)
    choices,objective=(first_order(features,W,y)if gradient else best(features,W,y,ALL))
    result=edit(model,family,choices)
    f=gather(features,np.array([choices]))
    native=run(exe,result,x)
    assert np.array_equal(native[:,:8],f)
    z=native[:,8:18]
    assert abs(objective-float(losses(z,y).mean()))<1e-12
    return dict(choices=choices,digest=sha(result),words=int(sum(params(model)!=params(result))),
                **score(z,y))


def plan(exe,i,x,y):
    models=pair(i)
    out={}
    base=run(exe,models['original'],x)
    for head,model in models.items():
        ref=run(exe,model,x)
        assert np.array_equal(base[:,:8],ref[:,:8])
        g,ids=head_gradient(model,ref[:,:8],y)
        native=run(exe,g,x)
        out[head]=dict(digest=sha(model),base=score(ref[:,8:18],y),
                       readout=dict(ids=ids,digest=sha(g),words=int(sum(params(model)!=params(g))),
                                    **score(native[:,8:18],y)))
    for name in ('cross','local'):
        features=[base[:,:8]]
        for code in range(1,9):
            trial=edit(models['original'],name,[code]*4)
            a=run(exe,trial,x)
            assert np.array_equal(base[:,18:22],a[:,18:22])
            features.append(a[:,:8])
        f=np.array(features)
        for head,model in models.items():
            out[head][name]=selected(exe,model,y,x,name,f,False)
            if name=='cross':out[head]['linear']=selected(exe,model,y,x,name,f,True)
    for head,row in out.items():
        assert row['cross']['ce']<=row['linear']['ce']+1e-12
        for name in ('linear','cross','local','readout'):
            assert row[name]['ce']<=row['base']['ce']+1.e-12
        print(i,head,[(k,round(row[k]['ce'],7),row[k]['hits'],row[k].get('choices'))for k in
              ('base','cross','linear','local','readout')],flush=True)
    return out


if __name__=='__main__':
    x,y,h=sample(True)
    info=dict(code=commit_hashes(),n=len(y),ids=h,fit=PIN_FIT,metadata=PIN_META,source=PIN_SRC)
    with build()as exe:
        info['plans']={tag:plan(exe,i,x,y)for i,tag in enumerate(TAGS)}
    save('plan.json',info)
