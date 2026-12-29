"""Replay instruction predictions using a hidden Markov chain for expert selection."""
from hierarchy import *
from math import fsum
import unittest


def direct(bank,labels,pi):
    t=.95*np.eye(len(pi))+.05*np.broadcast_to(pi,(len(pi),len(pi)))
    state=pi.copy()
    out=[]
    for prediction,y in zip(bank,labels,strict=True):
        out.append(state@prediction)
        joint=state*prediction[:,y]
        state=(joint@t)/sum(joint)
    return np.asarray(out)


def verify():
    for row in (HERE/'FREEZE.sha256').read_text().splitlines():
        digest,path=row.split()
        check(hashlib.sha256((HERE/path).read_bytes()).hexdigest()==digest,path)
    panel=json.loads((HERE/'panel.json').read_bytes())
    results=HERE/'results'
    ledger=json.loads((results/'report.json').read_bytes())
    prior=json.loads((results/'prior.json').read_bytes())
    a,b=split(panel)
    check((a,b)==(prior['A'],prior['B']),'partition')
    bank={n:programs(panel[n])[0] for n in a+b}
    y=causes(a+b,panel)
    cumulative=np.zeros(len(PROGRAMS))
    for n in a:
        p=bank[n][np.arange(len(y[n])),:,y[n]]
        cumulative+=np.log(p).sum(axis=0)/len(p)
    pi=.25*UNIFORM+.75*softmax(2*cumulative)
    check(abs(pi-prior['initial']).max()<1e-13,'posterior')
    observed={stream(panel[n]) for n in a}
    keep={}
    for n in b:
        if stream(panel[n]) not in observed:
            keep.setdefault(stream(panel[n]),n)
    unique=list(keep.values())
    def statistic(names):
        return {k:float(np.mean([ledger['metrics'][k]['sources'][n]['nll'] for n in names]))
                for k in ('0.1B','reset','suffix','prior_count','temporal_suffix','count_only','inherited')}
    full=np.vstack([direct(bank[n],y[n],pi) for n in b])
    reset=np.vstack([direct(bank[n],y[n],UNIFORM) for n in b])
    with np.load(results/'observations.npz',allow_pickle=False) as store:
        check(np.array_equal(store['classes'],np.concatenate([y[n] for n in b])),'labels')
        err=float(max(abs(store['exact']-full).max(),abs(store['reset']-reset).max()))
        check(err<1e-12,'HMM')
        physical=store['primary']
        keys=store['keys']
    comparison={}
    for name,pred in [('inherited',full),('reset',reset),('0.1B',physical)]:
        expected=ledger['metrics'][name]
        fileloss=[]
        for n in b:
            i,j=ledger['group_indices'][n]
            q=pred[i:j]
            loss=-np.log(q[np.arange(j-i),y[n]])
            fileloss.append(fsum(loss)/(j-i))
        check(abs(np.mean(fileloss)-expected['equal_file_nll'])<1e-12,'file loss')
        comparison[name]=float(np.mean(fileloss))
    f=Field('0.1B')
    z=[]
    for n in b:
        f.reset()
        i,j=ledger['group_indices'][n]
        check(keys[i:j].tolist()==[j for _,j,y in panel[n]],'event keys')
        for k in range(i,j):
            z.append(f.forecast(int(keys[k]),full[k]))
        check(f.inspect()['within_tolerance'],'drift')
    actual=float(np.max(abs(np.stack(z)-physical)))
    check(actual<2e-6,'matrix')
    return dict(recomputed=comparison,hidden_chain_error=err,physical_difference=actual,
       deduplicated_B_excluding_A=dict(n=len(unique),events=sum(len(panel[k]) for k in unique),
            by_file_nll=statistic(unique)),exact_A_repeats=len(a)-len(observed))


class Checks(unittest.TestCase):
    def test_chronology(self):
        r=[[i,i%4,i%6] for i in range(22)]
        alt=[item.copy() for item in r]
        alt[14][-1]=4
        z,p=programs(r)[0],programs(alt)[0]
        np.testing.assert_array_equal(z[:15],p[:15])
        self.assertGreater(np.max(abs(z[15:]-p[15:])),.001)
        a=mix(z,[v[2] for v in r],UNIFORM,.05)
        b=mix(p,[v[2] for v in alt],UNIFORM,.05)
        np.testing.assert_array_equal(a[:15],b[:15])

    def test_empty_or_single(self):
        x=Suffixes(None)
        b=Observer().predict(1)
        a,c=x.predict(1,b)
        self.assertTrue(np.array_equal(a,b['prior_count']))
        self.assertTrue(np.array_equal(c,b['hcsn92']))

    def test_history_bound(self):
        s=Suffixes(None)
        for i in range(100):
            j=i%3
            s.predict(j,Observer().predict(j))
            s.reveal(j,0)
            self.assertLessEqual(len(s.prefix),4)
            self.assertLessEqual(len(s.table),4*3)

    def test_holdout(self):
        self.assertLess(verify()['hidden_chain_error'],1e-12)

if __name__=='__main__':
    print(json.dumps(verify(),indent=2,sort_keys=True))
