"""Single-prefix interface for the frozen five-word reserve, without test machinery."""
from memory import BASE,CTX,action,LABELS,descendants,request,inputs,math,MARGIN
from closure import Complete
from reserve import Reserve
from sparse_action import bernoulli
import random


class FrozenReserve(Reserve):
    """Use the same lookup as the study, checking the action with a read-only dot."""
    def __init__(self):
        super().__init__(Complete())
        del self.reloaded

    def validate(self,p,state,changes,y):
        pred=BASE.predict(p,state)
        h=inputs(p,state,pred)
        # Local references only. No candidate checkpoint or replacement tensor.
        lookup={(i,j):v for i,j,v in changes}
        n=BASE.network
        scores=[]
        for i in range(4):
            value=math.fsum(h[j]*lookup.get((i,j),n["w2"][i,j]) for j in range(48))
            scores.append(value+lookup.get((i,48),n["b2"][i]))
        belief=BASE.sigmoid(scores[-1])
        out=[0.,*scores[:3],1-2*belief,2*belief-1]
        other=max(v for j,v in enumerate(out) if j!=4+y and CTX.legal(p,state)[j])
        if not out[4+y]-other>=MARGIN/2:
            raise ArithmeticError("readout margin not reproduced")

    def online(self,p,state,bit=None):
        pred=BASE.predict(p,state)
        current=action(p,state,pred)
        if current in LABELS:
            return current
        leaves=descendants(p,state,(),None,[])
        q,_=request(p,pred,leaves,state)
        if q is None:
            return current
        try:
            accepted=self.pick(p,state,pred,q)
        except ArithmeticError:
            return current
        if not accepted:
            return current
        if bit is None:
            entropy=random.SystemRandom()
            bit=lambda:entropy.getrandbits(1)
        return 4+bernoulli(q,bit)
