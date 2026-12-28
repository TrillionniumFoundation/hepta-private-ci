"""Select two-bit receivers only on training folds. Re-evaluate six separate public files."""
from balance import *
from intent import first
from edge import BOOK
def rules(labels,obs,u,c):
    base=len(u)*1024*14+1
    score=(u[:,:,1]*base-u[:,:,3])*base-u[:,:,2]
    for part in range(3):
        w=noisy(c,part)
        mass=w[labels].repeat(2,axis=0).ravel()
        ix=mass>0
        ys=np.tile(np.arange(6),len(u))[ix]
        z=np.repeat(obs.reshape(-1,17),6,axis=0)[ix]
        v=np.repeat(score,6,axis=0)[ix]*mass[ix,None]
        for name,model in learn(ys,z,v,ks=(4,)).items():
            yield str(part)+name[1:],model

def cross(s,fn,decoder):
    text,t,src,y=panel(s)
    x=np.stack([encode(b) for b in text])
    _,uid=np.unique(x,axis=0,return_inverse=True)
    allowed=(t<74)&~np.isin(uid,uid[t>=74])
    keys=s.groups['train']+s.groups['test']
    obs=np.array([[sensors(s,k,m)[:-1] for m in (False,True)] for k in keys])
    table=replay(s,fn).astype('int64')
    label=np.array([GOALS.index(s.goal(k)) for k in keys[:74]])
    sums={'all':{},'kept':{}}
    folds=[]
    for outer in range(5):
        ev=(t<74)&(t%5==outer)
        fit=allowed&(t%5!=outer)&~np.isin(uid,uid[ev])
        assert fit.any()
        hold=send(x,y,fit,ev).repeat(2)
        known=allowed[ev].repeat(2)
        c=np.zeros((6,6),int)
        widths=[]
        for inner in range(5):
            if inner==outer:continue
            a=fit&(t%5==inner)
            b=fit&(t%5!=inner)&~np.isin(uid,uid[a])
            assert b.any() and not set(uid[b])&set(uid[a|ev])
            if a.any():
                pred=send(x,y,b,a)
                np.add.at(c,(y[a],pred),1)
            widths.append([int(a.sum()),int(b.sum())])
        assert c.sum()==int(fit.sum())
        train=np.arange(74)[np.arange(74)%5!=outer]
        assert not set(t[ev])&set(train)
        folds.append(dict(outer=outer,train=len(train),inner=widths,sender=int(fit.sum())))
        for tag,model in rules(label[train],obs[train],table[train].reshape(-1,6,5),c):
            out,used=route(model,hold,obs[t[ev]].reshape(-1,17))
            val=table[t[ev].repeat(2),np.tile([0,1],ev.sum()),out]
            for part,rows in (('kept',known),('all',np.ones(len(known),bool))):
                sums[part].setdefault(tag,np.zeros(5,int))
                sums[part][tag]+=val[rows].sum(0)
    picks={}
    for board,vals in sums.items():
        for cost in (0,1):
            def key(k):
                _,clean,writes,extra,_=vals[k]
                return (int(clean-cost*extra),-int(extra),-int(writes),-int(k[2]),-int(k[0]))
            picks[board+str(cost)]=max(vals,key=key)
    # Frozen candidates shared with the calibration experiment.
    read=json.loads((D/'balanced.json').read_bytes())['models']
    models={str(part)+'x'+str(d):read[str(part)+'/-1']['rules']['4x'+str(d)]
            for part in range(3) for d in range(3)}
    manifest=json.loads((R/'replication/manifest.json').read_bytes())
    tests=s.groups['test']
    a=[]; tasks=[]; missing=0
    for rel,digest in manifest.items():
        data=(s.repo/rel).read_bytes()
        assert hashlib.sha256(data).hexdigest()==digest
        for rec in json.loads(data)['simulations']:
            if rec['task_id'] not in tests:continue
            prompt=first(rec['messages'])
            if not prompt:
                missing+=1
                continue
            a.append(encode(prompt))
            tasks.append(tests.index(rec['task_id'])+74)
    assert len(a)==640 and missing==320
    unseen=np.array([v.tobytes() not in set_x for set_x in [{w.tobytes() for w in x}] for v in a])
    assert unseen.sum()==22
    w=linear(x[allowed],y[allowed]).astype('int64')
    query=combo(np.stack(a)@w).argmax(1)
    newt=np.asarray(tasks)
    gold=np.array([GOALS.index(s.goal(k)) for k in keys])[newt]
    replication={}
    for state in (0,1):
        seen=obs[newt,state]
        packed=seen@(2**np.arange(17))
        ans={name:route(m,query,seen)[0] for name,m in models.items()}
        ans['wire']=np.array([decoder(4*int(v)+BOOK[g]) for v,g in zip(packed,query)])
        for name,action in ans.items():
            rows=table[newt,state,action]
            replication[name+'/'+str(state)]=dict(totals=rows.sum(0).tolist(),
                    correct=int((action==gold).sum()),unseen=rows[unseen].sum(0).tolist(),
                    paired=np.bincount(newt-74,weights=rows[:,1],minlength=40).astype(int).tolist())
    assert replication['wire/0']['totals'][1]==320
    return dict(folds=folds,boards={k:{z:b.tolist() for z,b in v.items()} for k,v in sums.items()},
                choices=picks,replication=replication,rejected=missing)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        build=compiler(sys.argv[2],tmp)
        actor,h=build(tmp/'actor.so',(T/'evidence/merged.hia').read_bytes())
        decoder,d=build(tmp/'decoder.so',(HERE/'native/decoder.hia').read_bytes())
        assert h==json.loads((HERE/'evidence/results.json').read_bytes())['machine']
        assert d==json.loads((HERE/'native/native.json').read_bytes())['decoder_sha256']
        print(json.dumps(cross(Suite(Path(sys.argv[1])),actor,decoder),sort_keys=True,indent=2))
