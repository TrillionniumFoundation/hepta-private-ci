"""Dimension of exact full-width score spaces on each actual training panel."""
from rank import corpus,greedy,read,fit,decide,rank,rank_small
from pathlib import Path
import numpy as np,sys,json

def test(root):
    x,y,s,q,t,ids=corpus(root)
    table=np.array(read('intent/evidence/table.json'))
    reports=[]
    for stage in read('dual/purge.json')['trail']:
        a,b=x.T@x,x.T@y
        idx=greedy(a,b)
        testrows={r.tobytes() for r in q[:,idx]}
        keep=np.array([r.tobytes() not in testrows for r in x[:,idx]])
        assert len(x)==stage['train'] and keep.sum()==len(x)-stage['deleted']
        # Train and evaluation ranks are different questions. A nonzero minor
        # modulo a prime is also nonzero over Q. Check upper bound by row rank.
        z=np.unique(x.astype('int64'),axis=0)
        r=rank(z@z.T)
        gram=np.unique(q.astype('int64'),axis=0)@z.T
        lower=rank_small(gram,1000003)
        assert lower<=r
        if lower!=r:
            assert rank(gram.T@gram)==lower
        u=decide(q@fit(a,b,list(range(513))))
        v=decide(q[:,idx]@fit(a,b,idx))
        def per_task(yhat):
            return np.bincount(ids,weights=table[ids,0,yhat,1]).astype('int64')
        base=per_task(u)
        new=per_task(v)
        assert base.sum()==stage['all_scores']['all']['original']['clean']
        assert new.sum()==stage['all_scores']['selected']['original']['clean']
        delta=new-base
        assert len(delta)==40
        loo=delta.sum()-delta
        reports.append(dict(training=len(x),distinct=len(z),rank=r,score_dimension=3*r,
                     test_rank=lower,test_dimension=3*lower,
                     delta=delta.tolist(),win=int((delta>0).sum()),tie=int((delta==0).sum()),
                     loss=int((delta<0).sum()),range_leave_one_eval_task=[int(loo.min()),int(loo.max())]))
        if keep.all():break
        x,y=x[keep],y[keep]
    assert keep.all()
    return reports
if __name__=='__main__':
    print(json.dumps(test(Path(sys.argv[1])),indent=2,sort_keys=True))
