"""Repeated nested profile subsets at constant total training weight. Exploratory, not fresh holdout."""
from smallio import *
def run():
    test,_=dataset('test')
    locked=json.loads((D/'dev.json').read_text())['selection']
    values=defaultdict(Counter);nseeds=24
    out={};counts={}
    for dm,d in test.items():
        ids,U,score=d.judge('test')
        train=d.train()
        X,Y,w=d.batch(train)
        tasks={p:np.array([i for i in range(len(train))if d.keys[train[i]][0]==p])for p in d.full}
        n=len(tasks)
        def timepoint(G,H,q):
            f=direct(G,H,locked[dm]['gs']*q/n)
            return score((U@f).argmax(1))['by']
        splits=[1,math.ceil(n/4),math.ceil(n/2),math.ceil(n*.75),n]
        counts[dm]=splits
        rng=np.random.default_rng(4379)
        paths=[]
        for k in range(nseeds):
            order=rng.permutation(n);hist=[]
            G=np.zeros((X.shape[1],X.shape[1]));H=np.zeros((X.shape[1],Y.shape[1]))
            prev=0
            for stage,q in enumerate(splits):
                sel=np.concatenate([tasks[d.full[j]]for j in order[prev:q]])
                g,h=mass(X[sel],Y[sel],w[sel])
                G+=g;H+=h
                by=timepoint(G,H,q)
                hist.append(np.mean(list(by.values())))
                values[(k,stage)].update(by)
                prev=q
            paths.append(hist)
        out[dm]=paths
    matrix=np.array([[np.mean(list(values[k,j].values()))for j in range(5)]for k in range(nseeds)])
    assert np.ptp(matrix[:,-1])<1.e-10
    assert abs(matrix[0,-1]-json.loads((D/'transfer.json').read_text())['scores']['gs'])<1.e-10
    summary=dict(used_profiles=counts,mean=matrix.mean(0).tolist(),min=matrix.min(0).tolist(),max=matrix.max(0).tolist(),
                 drops=(np.diff(matrix,axis=1)<0).sum(0).tolist(),any_drop=int((np.diff(matrix,axis=1)<0).any(1).sum()),
                 best_smaller_beats_all=int((matrix[:,:-1].max(1)>matrix[:,-1]).sum()))
    print(summary,flush=True)
    (D/'growth.json').write_text(json.dumps(dict(paths=out,combined=matrix.tolist(),summary=summary),sort_keys=True,indent=1)+'\n')
if __name__=='__main__':run()
