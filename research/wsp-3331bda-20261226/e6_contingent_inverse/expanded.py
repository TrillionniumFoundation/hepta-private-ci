"""Recheck the bound without relying on initial boxes valid only for R=5/8."""
from inverse import instance,HERE,record,F,sys,json
from separator import Pair,NODES,GRID,TICK
from obstruction import dot
from robustness import norm

TEST=F(33,50)
class Larger(Pair):
    def __init__(self,p,a,b):
        super().__init__(p,a,b)
        self.initial=[(l-GRID//4,r+GRID//4) for l,r in self.initial]
        self.lo,self.hi=(z*TICK//GRID for z in self.initial[13])
        for j in NODES:
            left,right=(F(u,GRID) for u in self.initial[j])
            center=dot(self.h[j],self.W[3])
            assert min(center-left,right-center)>TEST*norm(self.h[j])

    def exact(self,rows,support):
        out=super().exact(rows,support)
        return out if out>TEST**2 else F(0)

def run(mode):
    p,old,batch,value=instance()
    s=Larger(p,batch[8][1],batch[9][1])
    name='expanded.json'
    proof=json.loads((HERE/name).read_text()) if mode=='verify' else s.generate_pair(s.lo,s.hi)
    result=s.audit(proof)
    assert result>TEST**2
    print(record(name,proof,mode),s.lo,s.hi,len(proof),float(result))
    return result

if __name__=='__main__':
    run(sys.argv[1])
