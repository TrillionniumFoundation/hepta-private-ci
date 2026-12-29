"""Look for a near-threshold proposal change in a legal synthetic event."""
import sys
from spectral import *
from program import pick
from infer import verified_model
from model import save


def compare(m,x):
    z=m.predict(m.run(x)[0])[0,0,5]
    return dict(scores=z.tolist(),decision=int(pick(z,x[0,0,16:20].astype(bool))))


def find():
    m=verified_model('0.1B')
    hot={(l,j):m.matrix(l,j) for l in range(m.layers) for j in range(4)}
    m.matrix=lambda l,j:hot[l,j]
    z=Spectral('0.1B')
    count=0
    for tgt in range(4):
        x=np.zeros((1,1,32),F)
        x[0,0,16+tgt]=1
        x[0,0,4+tgt]=1
        x[0,0,28+tgt]=.75
        low,high=-1.,1.
        for depth in range(26):
            val=F(.5*(low+high))
            x[0,0,20+tgt]=val
            ref=compare(m,x)
            alt=compare(z,x)
            count+=1
            if ref['decision']!=alt['decision']:
                return dict(synthetic=True,found=True,count=count,target=tgt,
                    event=x[0,0].tolist(),dense=ref,dct64=alt)
            if ref['decision']==4:
                low=float(val)
            else:
                high=float(val)
    return dict(synthetic=True,found=False,count=count)


if __name__=='__main__':
    v=find()
    save(sys.argv[1],v)
    print(v)
