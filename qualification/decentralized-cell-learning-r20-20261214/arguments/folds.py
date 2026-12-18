"""Frozen first-tool language/state predictors, recreated without keeping any text."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'sequence').exists() else D.parent/'r20'
sys.path.insert(0,str(R/'sequence'))
from train import (features,Corpus,isolate,converge,endpoints,reg,invmul,d,N,K,TOOLS,np,json,hashlib,L)

def split(tau):
    corpus=Corpus(tau);starts=endpoints(tau)
    frozen=json.loads((R/'views/words.json').read_bytes())
    labels=json.loads((R/'sequence/results.json').read_bytes())
    trmask=np.zeros((20,N),bool);tefold=np.full(N,-1,int);pred=np.full(N,-1,int)
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr,history,b=converge(corpus,starts,isolate(corpus,starts,tr,te),te)
        assert history==frozen['sizes'][f] and not trmask[f].any()
        assert (tefold[te]<0).all()
        trmask[f,tr]=True
        tefold[te]=f
        for bit in (0,1):
            r=tr[d.X[tr,47]==bit];q=te[d.X[te,47]==bit]
            _,a,x=list(features(r,q,b))[-1]
            pred[q]=(x@invmul(reg(a.T@a),a.T@d.Y[r])).argmax(1)
        print(f,file=sys.stderr,flush=True)
    assert (tefold>=0).all() and (pred>=0).all() and (pred<K).all()
    padded=np.zeros((N,L),dtype='u1');padded[:,0]=pred
    assert hashlib.sha256(padded.tobytes()).hexdigest()==labels['methods']['joint/first']['sha']
    assert sum(d.y==pred)==11298
    return trmask,tefold,pred

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    np.savez(sys.argv[2],*split(Path(sys.argv[1])))
