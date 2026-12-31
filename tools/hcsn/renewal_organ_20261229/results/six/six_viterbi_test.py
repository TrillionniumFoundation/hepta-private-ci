"""Exhaustively sum short paths, disjoint from the search recursion."""
import numpy as np,json,itertools,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from six_states import SIZES,W
from six_viterbi import search

def enumerate_paths(a,leave,gaps):
    n,w,h=a.shape
    field=7+6*h
    factor=np.log(leave)
    rest=np.log1p(-leave)
    y,u=np.log(gaps);b,v=np.log1p(-gaps)
    best=(-np.inf,None)
    number=0
    for values in itertools.combinations_with_replacement(range(field),n-6*h):
        count=np.bincount(values,minlength=field)
        d=0;start=0;words=[];acc=0.
        for j,k in enumerate((*SIZES,0)):
            silence=count[j*(h+1)]
            if silence:
                acc+=y[j]+(silence-1)*v[j]+u[j]
                d+=silence
            else:acc+=b[j]
            if not k:break
            totals=np.zeros(k)
            for r in range(h):
                length=1+count[j*(h+1)+1+r]
                totals+=a[d:d+length,start:start+k,r].sum(0)+factor[start:start+k]+(length-1)*rest[start:start+k]
                d+=length
            words.append(int(totals.argmax()))
            acc+=totals.max()
            start+=k
        assert d==n
        if acc>best[0]:best=(acc,words)
        number+=1
    return best,number
def test():
    rng=np.random.default_rng(77510)
    maxdiff=0.;cases=0;paths=0
    for h in (1,2,3):
        lens=np.arange(6*h-1,6*h+4)
        for j in range(3):
            leave=rng.uniform(.01,.99,W);gap=rng.uniform(.01,.99,(2,7))
            a=rng.normal(size=(len(lens),lens.max(),W,h))
            words,score=search(a,lens,leave,gap)
            assert np.all(words[0]==-1)and score[0]==-np.inf
            for i,n in enumerate(lens[1:],1):
                (t,y),num=enumerate_paths(a[i,:n],leave,gap)
                maxdiff=max(maxdiff,abs(t-score[i]))
                assert y==words[i].tolist()and maxdiff<1.e-11
                paths+=num;cases+=1
                one,value=search(a[i:i+1,:n],np.array([n]),leave,gap)
                assert np.array_equal(words[i],one[0]) and score[i]==value[0]
    return dict(seed=77510,paths=paths,cases=cases,too_short=9,maxdiff=float(maxdiff))
if __name__=='__main__':print(json.dumps(test(),sort_keys=True,indent=1))
