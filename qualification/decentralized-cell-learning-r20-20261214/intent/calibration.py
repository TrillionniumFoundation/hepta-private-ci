"""Post-hoc frozen 32-way calibration controls. No dispatch to instruments."""
from bottleneck import (np, sensors, solutions, decode, replay, combo, assess, Suite, panel, encode,
    argparse, Path, HERE, compiler, tempfile, T, json, GOALS)
from collections import defaultdict
from itertools import product

LAM=np.array([.03125,.125,.5,2.,8.,32.,128.,512.])
TEXT=np.exp2(np.arange(-12,20,dtype=float))
ADJ=(.0625,.25,1.,4.)
PEN=list(product(ADJ,LAM))
WGT=(0.,.25,.5,1.)
DEV=list(product(WGT,LAM))
PARTS=solutions()
P4=PARTS[PARTS.max(1)==3]
SUB=np.linspace(0,len(P4)-1,32,dtype=int)
assert len(P4)==65 and len(set(SUB))==32

def q(w):
    return np.rint(w*2**24).astype(np.int64)

def ridge(x,t,levels):
    g=x.T@x
    u=x.T@t
    eye=np.eye(g.shape[0])
    return [q(np.linalg.solve(g+v*eye,u)) for v in levels]

def predictions(o,x,truth,allowed,groups):
    # One row per trial under each intervention. For the device model each
    # task is counted once per arm, independent of language multiplicity.
    y=np.column_stack([np.eye(3)[truth//2],np.eye(2)[truth%2]])
    first=np.arange(len(x))%2==0
    out=defaultdict(list)
    for f in range(6):
        avail=groups<74
        if f==5:
            test=~avail
        else:
            test=avail & (groups%5==f)
            avail=avail & ~test
        ok=avail & allowed & first
        take=np.flatnonzero(test)
        # Every prediction table resides on disjoint held rows of the same key.
        def save(key,rows):
            out[key].append((take,np.asarray(rows,dtype=np.int8)))
        z=o[test]
        xt=x[test]
        vocab=ridge(x[ok],y[ok],TEXT)
        language=[xt@w for w in vocab]
        save('language',[combo(v).argmax(1) for v in language])
        sender=language[17]
        assert TEXT[17]==32
        send=combo(sender).argmax(1)
        row=np.unique(groups[avail]*2+(~first[avail]),return_index=True)[1]
        pos=np.flatnonzero(avail)[row]
        u=o[pos]
        target=y[pos]
        models=[]
        for alpha in WGT:
            factor=np.where(first[pos],1,alpha)**.5
            models+=ridge(u*factor[:,None],target*factor[:,None],LAM)
        score=[combo(z@w) for w in models]
        save('device',[d.argmax(1) for d in score])
        base=score[29]
        assert DEV[29]==(1.,32.)
        save('wire',[*decode(send,base,P4[SUB])])
        save('wire_all',np.vstack([decode(send,d,P4) for d in score]))
        # Additive full-score exchange and two centralized controls.
        add=[]
        residual=[]
        for n,(scale,lam) in enumerate(PEN):
            w=models[24+n%8]
            add.append(combo(xt@vocab[17]+scale*(z@w)).argmax(1))
            rr=y[ok]-o[ok]@w/2**24
            dr=ridge(x[ok],rr,[lam*scale])[0]
            residual.append(combo(z@w+xt@dr).argmax(1))
        save('scores',add)
        save('residual',residual)
        # Keep all receiver rows. Missing utterances have a zero vector and
        # no sender intercept. Both simulations for one utterance have mass 1/2.
        joint=[]
        mat=np.column_stack([o[avail],x[avail]*allowed[avail,None]])
        query=np.column_stack([z,xt])
        gram=mat.T@mat*.5
        rhs=mat.T@y[avail]*.5
        for scale,lam in PEN:
            diag=np.r_[np.ones(18),np.full(x.shape[1],scale)]*lam
            w=q(np.linalg.solve(gram+np.diag(diag),rhs))
            joint.append(combo(query@w).argmax(1))
        save('central',joint)
    results={}
    for k,batches in out.items():
        pos=np.concatenate([b[0] for b in batches])
        assert np.array_equal(np.sort(pos),np.arange(len(x)))
        results[k]=np.concatenate([b[1] for b in batches],axis=1)[:,np.argsort(pos)]
    return results

def tune(outcomes,signals,task,flag,truth):
    fit=task<74
    selected={}
    for name,values in signals.items():
        assert len(values)==(2080 if name=='wire_all' else 32)
        totals=outcomes[task[fit],flag[fit],values[:,fit]].sum(1)
        pick=max(range(len(values)),key=lambda i:(totals[i,1],-totals[i,3],-totals[i,2]))
        best=values[pick,~fit]
        metrics=assess(outcomes,best,task[~fit],flag[~fit],truth[~fit])
        if name=='wire_all':
            a,b=divmod(pick,65)
            control=dict(model=DEV[a],partition=P4[b].tolist())
        elif name=='wire':
            control=dict(model=[1,32],partition=P4[SUB[pick]].tolist())
        elif name=='device':control=DEV[pick]
        elif name=='language':control=TEXT[pick]
        else:control=PEN[pick]
        selected[name]=dict(candidates=len(values),pick=pick,settings=control,
            train=totals[pick].tolist(),by_training_option=totals.tolist(),test=metrics)
    return selected

def bound(outcomes,task,flag,truth,ids,o):
    result={}
    for m,mode in enumerate(('original','joint')):
        take=(task>=74)&(flag==m)
        for signal in ('text','device','both'):
            classes=defaultdict(list)
            for j in np.flatnonzero(take):
                key=(ids[j] if signal!='device' else -1,tuple(o[j]) if signal!='text' else ())
                classes[key].append(j)
            clean=correct=ambiguous=0
            for subset in classes.values():
                freq=np.bincount(truth[subset])
                ambiguous+=int((freq>0).sum()>1)
                correct+=int(max(freq))
                clean+=int(outcomes[task[subset],m,:,1].sum(0).max())
            result[signal+'_'+mode]=dict(classes=len(classes),joint_label=correct,conflicts=ambiguous,clean=clean)
    return result

def experiment(s,fn):
    text,i,j,y=panel(s)
    keys=s.groups['train']+s.groups['test']
    hardware=np.array([[sensors(s,k,m) for m in (False,True)] for k in keys],dtype=float)
    task=i.repeat(2)
    shift=np.tile([0,1],len(i))
    x=np.stack([encode(v) for v in text]).repeat(2,axis=0).astype(float)
    o=hardware[task,shift]
    truth=y.repeat(2)
    _,ids=np.unique(x,axis=0,return_inverse=True)
    outcomes=replay(s,fn)
    result=dict(ceiling=bound(outcomes,task,shift,truth,ids,o))
    for purge in (False,True):
        keep=~np.isin(ids,ids[task>=74]) if purge else np.ones(len(ids),bool)
        signals=predictions(o,x,truth,keep,task)
        result['purged' if purge else 'normal']=tune(outcomes,signals,task,shift,truth)
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('tau')
    parser.add_argument('hepta')
    a=parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        b=Path(tmp)
        fn,sha=compiler(a.hepta,b)(b/'merged.so',(T/'evidence/merged.hia').read_bytes())
        assert sha==json.loads((HERE/'evidence/results.json').read_bytes())['machine']
        r=experiment(Suite(a.tau),fn)
    print(json.dumps(r,sort_keys=True,separators=(',',':')))
