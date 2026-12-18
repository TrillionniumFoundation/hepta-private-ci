"""Receiver-side training with class noise learned from four source counts."""
from trees import *
def noisy(counts,part):
    assert part in (0,1,2)
    conf=counts.copy()
    for k,row in enumerate(conf):
        if not row.any():row[k]=1
    c=conf.sum(1)
    scaled=(part*conf+(2-part)*np.diag(c))*1024
    div=2*c[:,None]
    w=scaled//div
    for i,row in enumerate(scaled%div):
        add=1024-int(w[i].sum())
        if add:w[i,np.argsort(-row,kind='stable')[:add]]+=1
    assert np.all(w.sum(1)==1024)
    return w

def full(s,fn):
    text,task,src,y=panel(s)
    x=np.stack([encode(t) for t in text])
    _,uid=np.unique(x,axis=0,return_inverse=True)
    te=task>=74
    tr=(~te)&~np.isin(uid,uid[te])
    pred=np.full(len(tr),-1)
    for j in range(5):
        ev=tr&(task%5==j)
        fit=tr&(task%5!=j)&~np.isin(uid,uid[ev])
        pred[ev]=send(x,y,fit,ev)
    assert pred[tr].min()>=0
    counts=np.zeros((4,6,6),dtype='int64')
    np.add.at(counts,(src[tr],y[tr],pred[tr]),1)
    assert counts.sum()==200
    keys=s.groups['train']+s.groups['test']
    obs=np.array([[sensors(s,k,m)[:-1] for m in (False,True)] for k in keys])
    truth=np.array([GOALS.index(s.goal(k)) for k in keys[:74]])
    table=replay(s,fn).astype('int64')
    u=table[:74].reshape(-1,6,5)
    assert int(u[:,:,2:4].min())>=0 and int(u[:,:,2:4].max())<=14
    radix=len(u)*1024*14+1
    assert radix**3<2**64 and radix*radix*len(u)*1024<2**63
    value=(u[:,:,1]*radix-u[:,:,3])*radix-u[:,:,2]
    data=dict(counts=counts.tolist(),labels=np.bincount(truth,minlength=6).tolist(),radix=radix,models={})
    for drop in [-1,0,1,2,3]:
        keep=np.arange(4)!=drop
        c=counts[keep].sum(0)
        assert c.sum()==int((tr&(src!=drop)).sum())
        for part in ([0,1,2] if drop<0 else [1,2]):
            w=noisy(c,part)
            weight=w[truth].repeat(2,axis=0).reshape(-1)
            ix=weight>0
            scores=np.repeat(value,6,axis=0)[ix]*weight[ix,None]
            sensors_train=np.repeat(obs[:74].reshape(-1,17),6,axis=0)[ix]
            hyps=np.tile(np.arange(6),len(u))[ix]
            data['models'][str(part)+'/'+str(drop)]=dict(confusion=w.tolist(),rules=learn(hyps,sensors_train,scores))
    query=send(x,y,tr,te).repeat(2)
    visible=obs[task[te]].reshape(-1,17)
    for r in data['models'].values():
        for model in r['rules'].values():
            out,used=route(model,query,visible)
            model['test']=evalrow(y[te].repeat(2),task[te].repeat(2),out,used,table)
    return data
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        actor,sha=compiler(sys.argv[2],tmp)(tmp/'actor.so',(T/'evidence/merged.hia').read_bytes())
        assert sha==json.loads((HERE/'evidence/results.json').read_bytes())['machine']
        print(json.dumps(full(Suite(sys.argv[1]),actor),sort_keys=True,separators=(',',':')))
