"""Check the four materialized factor pairs and the full-rank curve."""
import csv
from data import *
from serve import Reader


def run():
    archive=json.loads((HERE/'models.json').read_bytes())
    scores=json.loads((HERE/'scores.json').read_bytes())
    curve=list(csv.DictReader((HERE/'curve.csv').open()))
    f,groups,held=next(folds())
    assert f==0 and len(curve)==32
    count=0
    max_diff=0.
    for t,label in enumerate(DOMAIN):
        for key in ('keep2','shared8'):
            model=archive[label][key]
            assert (model['target'],model['profile'])==(label,key)
            assert (model['seed'],model['budget'],model['fold'])==(29,4,0)
            for j,name in enumerate(DOMAIN):
                run=Reader(model,name)
                rows=held[j]
                values=np.asarray([run(z.tolist()) for z in flags[rows]])
                ref=model['forecast'][j]
                act=values.argmax(1)
                ht=act==y[rows]
                err=(act!=0)&(y[rows]==0)
                assert int(ht.sum())==ref['metrics'][0]
                assert int(err.sum())==ref['metrics'][2]
                assert hashlib.sha256(act.astype('u1').tobytes()).hexdigest()==ref['decisions']
                assert len(act)==ref['count']
                if key=='keep2' and t!=j:
                    tr=groups[j]
                    aug=np.vstack((X[tr],2*np.eye(62)))
                    target=np.vstack((Y[tr],np.zeros((62,27))))
                    w=np.linalg.lstsq(aug,target,rcond=None)[0]
                    written=np.array(run.projection).T@np.array(run.head).T
                    max_diff=max(max_diff,float(np.max(abs(written-w))))
                    assert np.max(abs(values-X[rows]@w))<1e-9
                count+=len(act)
    assert max_diff<1e-9
    for d in DOMAIN:
        for r,label in [(0,'local'),(4,'shared4'),(8,'shared8'),(12,'shared12')]:
            z=scores[d]['full']['metrics'][label]['target']
            assert float(curve[r][d+'_hit'])==z[0] and float(curve[r][d+'_net'])==z[3]
        assert int(curve[31][d+'_different'])==0
    print('standalone replay',count,'calls, donor coefficient max difference',max_diff)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    run()
