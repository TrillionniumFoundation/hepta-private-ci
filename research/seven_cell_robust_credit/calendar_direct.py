"""Independent reference. Refit from prior observations and reconstruct all position decisions."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from coverage_check import raw_table as second
from retention_check import raw_table as first
from weekly_frozen import encode
from weekly_verify import construct,fingerprint,prices,require

ARMS = ("R0","R3","R7","offset","mean","static")


def features(now,values,price):
    n = values.shape[1]
    require(0<n<=64,"sample")
    total = values.sum(axis=1)
    centered = ((n*values-total[:,None])**2).sum(axis=1)
    require(np.all(centered%n==0),"sum of deviations")
    squared = ((values-now[:,None])**2).sum(axis=1)
    return np.column_stack((total/(price*n),np.sqrt(centered//n)/(price*n),
                            np.abs(total-now*n)/(price*n),np.sqrt(squared/n)/price))


def memory(prior,past,x,p):
    data = np.concatenate((prior,past),axis=1)
    result = np.empty((len(x),28,9),dtype="<f4")
    for i in range(28):
        group = [j for j in range(i%4,28,4) if ((j//4+3)%7<5)==((i//4+3)%7<5)]
        other = [j for j in group if j!=i]
        values = np.concatenate((data[:,:,group].reshape(len(x),-1),x[:,other]),axis=1)
        broad = features(x[:,i],values,p)
        result[:,i,4:8] = broad
        result[:,i,:4] = features(x[:,i],data[:,:,i],p) if data.shape[1] else broad
        result[:,i,8] = data.shape[1]
    return result


def grouping(m):
    return [m[g::10] for g in range(10)]


def outputs(raw,tables,earlier,fees,k):
    current = raw[:,:-1,:]
    rows = {a:[] for a in ARMS}
    for i in range(current.shape[1]):
        x = current[:,i,:]
        local = current[:,:i,:]
        fixed = np.stack([construct(v.tolist(),None,int(p)) for v,p in zip(x,fees,strict=True)])
        for arm in ARMS:
            if arm=="static" and k!="C":
                rows[arm].append(rows["R7"][-1])
                continue
            if arm=="mean":
                frame = rows["R7"][-1].copy()
                frame[:,:,19] = frame[:,:,18]
                frame[:,:,33] = frame[:,:,32]
                rows[arm].append(frame)
                continue
            seed = earlier
            if arm=="R0":
                seed = earlier[:,:0,:]
            elif arm=="R3":
                seed = earlier[:,-3:,:]
            elif arm=="offset":
                seed = np.roll(earlier.reshape(len(x),earlier.shape[1],7,4),-1,axis=3).reshape(earlier.shape)
            calculation = memory(seed,local[:,:0,:] if arm=="static" else local,x,fees)
            frame = fixed.copy()
            frame[:,:,16:21] = calculation[:,:,:5]
            frame[:,:,31:] = calculation[:,:,5:]
            rows[arm].append(frame)
    tables[k] = {a:np.stack(seq,axis=1) for a,seq in rows.items()}

def matrix(table):
    return np.asarray([table[i+1] for i in range(370)],dtype=np.int64).reshape(370,-1,28)


def targets(raw,p):
    change = np.abs(raw[:,1:,:]-raw[:,:-1,:])
    return (change+p[:,None,None])/(change.sum(axis=2)+28*p[:,None])[:,:,None]


def ordered(a,b):
    return np.concatenate([np.concatenate([x.reshape((-1,)+x.shape[3:]),y.reshape((-1,)+y.shape[3:])])
                           for x,y in zip(grouping(a),grouping(b),strict=True)])


def solve(parts,label,w):
    parse = first if label=="retention" else second
    raw = parse(parts,w,"A",140)
    costs = prices(raw)
    p,cut = [np.array(t,dtype=np.int64) for t in zip(*(costs[col] for col in range(1,371)),strict=True)]
    a,b,c = matrix(raw),matrix(parse(parts,w,"B",112)),matrix(parse(parts,w,"C",168))
    table = {}
    bank = np.concatenate((a[:,:4,:],b[:,:3,:]),axis=1)
    outputs(a,table,bank[:,:0,:],p,"A")
    outputs(b,table,bank[:,:4,:],p,"B")
    outputs(c,table,bank,p,"C")
    y = ordered(targets(a,p),targets(b,p))
    require(y.shape==(72520,),"targets")
    evidence = [{} for _ in range(10)]
    for h in (0,3,7):
        seq = bank[:,7-h:,:]
        moments = np.stack([np.full((370,28),h,dtype=np.int64),seq.sum(axis=1),(seq**2).sum(axis=1)],axis=-1)
        for g,block in enumerate(grouping(moments)):
            evidence[g][h] = sha256(block.astype("<u8").tobytes()).hexdigest()
    results = [{} for g in range(10)]
    proofs,actions = {},{}
    for key in ARMS:
        x = ordered(table["A"][key],table["B"][key])
        require(x.shape==(72520,35),"observations")
        m = ExtraTreesRegressor(n_jobs=1,n_estimators=48,max_features=.75,
                                min_samples_leaf=12,random_state=32150).fit(x,y)
        training = sha256(encode(m)).hexdigest()
        trace = sha256()
        action = []
        for g,view in enumerate(grouping(table["C"][key])):
            # Predict independently with the estimator API, not the HIA action selector.
            scores = m.predict(view.reshape(-1,35)).reshape(37,5,28)
            fixed = np.rint(scores*10**6).astype("<i8")
            trace.update(fixed.tobytes())
            known = c[g::10,:5,:]
            parent = known>cut[g::10,None,None]
            count = parent.sum(axis=2,keepdims=True)
            priorities = fixed*64+parent*32+np.arange(27,-1,-1)
            ranks = np.argsort(np.argsort(-priorities,axis=2),axis=2)
            chosen = ranks<count
            require(np.all(chosen.sum(axis=2,keepdims=True)==count),"budget")
            trace.update(chosen.astype(np.uint8).tobytes())
            action.append(chosen)
            fees = p[g::10,None,None]
            change = np.abs(known-c[g::10,1:,:])
            loss = (10**6*np.where(chosen,fees,change).sum(axis=2))//(28*fees[:,:,0]+change.sum(axis=2))
            hits = np.count_nonzero(chosen==(change>fees))
            results[g][key] = [int(loss.sum()),int(hits),int(chosen.sum())]
        proofs[key] = dict(training=training,trace=trace.hexdigest())
        actions[key] = np.stack(action,axis=0)
    def swaps(a,b):
        changed = np.count_nonzero(actions[a]!=actions[b],axis=-1)
        return [int(np.count_nonzero(changed)),int(changed.sum()//2)]
    diff = {arm:swaps(arm,"R7") for arm in ARMS}
    diff["R0-R3"] = swaps("R0","R3")
    return dict(wave=w,label=label,parameters=evidence,proofs=proofs,results=results,changes=diff,
                code=fingerprint(Path(__file__)))


if __name__=="__main__":
    root,label,w = sys.argv[1:]
    print(json.dumps(solve(Path(root),label,int(w)),sort_keys=True,separators=(",",":")))
