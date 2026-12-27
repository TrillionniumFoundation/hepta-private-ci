"""An immutable shared readout bank. No cloned E6 actors are needed for selection."""
from memory import (BASE,ROOT_B,CTX,sha256,codec,np,MARGIN,R,templates,possible,
                    math,request,descendants,action,LABELS)
from sparse_action import bernoulli
import random

MAGIC=b"PB01"
BINDING=sha256(codec.canonical(BASE.artifact["network"])).digest()


def compile_payload():
    x=(0.,.2,.4,.6,1.)
    contents=[]
    refs=[]
    positions={}
    for template in templates(False):
        keys=[]
        for j,k in enumerate(template):
            if not k:
                keys.append(j)
                continue
            if (j,k) not in positions:
                positions[j,k]=4+len(contents)
                step=R*math.sqrt(x[abs(k)])
                contents.append(ROOT_B[j]+(step if j==3 and k>0 else -step))
            keys.append(positions[j,k])
        refs.append(keys)
    assert len(contents)==20 and len(refs)==29
    return MAGIC+BINDING+np.asarray(contents,dtype="<f8").tobytes()+np.asarray(refs,dtype="u1").tobytes()


class Compact:
    def __init__(self,payload):
        if type(payload) is not bytes or payload!=compile_payload():
            raise ValueError("unknown vocabulary, order or E6 binding")
        # frombuffer on immutable bytes prevents enabling the writeable flag.
        self.payload=payload
        self.words=np.frombuffer(ROOT_B.astype("<f8").tobytes()+payload[36:196],dtype="<f8")
        self.reuse=np.frombuffer(payload[196:],dtype="u1").reshape(29,4)

    def forward(self,p,state,pred):
        h=np.r_[CTX.public_features(p,state),pred["mass"],pred["bank"]]
        net=BASE.network
        hidden=np.tanh(net["w1"]@h+net["b1"])
        bfree=net["w2"]@hidden
        assert (bfree+net["b2"])[3]==pred["logit"]
        # Gather bias words into scores. The original E6 tensors stay read-only.
        return bfree[None,:]+self.words[self.reuse]

    def pick(self,p,state,pred,q):
        out=self.forward(p,state,pred)
        masks=CTX.legal(p,state)
        peak=np.maximum(0.,np.max(np.where(masks[1:4],out[:,:3],-np.inf),axis=1))
        score=2*BASE.sigmoid(out[:,3])-1.
        selected=[]
        for y in possible(q):
            hits=np.flatnonzero((2*y-1)*score-peak>=MARGIN/2+1.e-13)
            if not len(hits):
                return
            selected.append(int(hits[0]))
        return tuple(selected)

    def online(self,p,state,bit=None):
        """Return the next E6 action using the public schedule and current evidence."""
        pred=BASE.predict(p,state)
        first=action(p,state,pred)
        if first in LABELS:
            return first
        leaves=descendants(p,state,(),None,[])
        q,_=request(p,pred,leaves,state)
        if q is None:
            return first
        heads=self.pick(p,state,pred,q)
        if not heads:
            return first
        if bit is None:
            source=random.SystemRandom()
            bit=lambda:source.getrandbits(1)
        y=bernoulli(q,bit)
        selected=heads[possible(q).index(y)]
        row=self.forward(p,state,pred)[selected]
        belief=BASE.sigmoid(row[3])
        got=action(p,state,dict(q=[0.,*row[:3],1.-2*belief,2*belief-1.]))
        assert got==4+y
        return got
