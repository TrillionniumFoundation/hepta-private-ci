"""Last development alternatives. No per-sentence routing."""
from adjust import Articulate
from edits import variant
from nasal import Nasal


class Alternative(Articulate):
    def __init__(self,page,k):
        super().__init__(page,9)
        n=Nasal(page,5 if k in [0,2] else 10)
        self.chain=n.chain
        self.ph[16]=n.ph[16]
        if k>=2:
            self.ph[9]=n.ph[9]
            self.ph[11]=n.ph[11]
            self.blend,self.nose=n.blend,n.nose

    def steps(self,ids):
        seq=[(0,32)]
        for j,i in enumerate(ids):
            if j:seq.append((0,self.gap*(1.5 if j==1 else 1)))
            seq+=self.chain if i==1 else super().steps([i])[1:-1]
        return seq+[(0,32)]


class Deny(Articulate):
    def __init__(self,page,k):
        super().__init__(page,9)
        self.k=k
        self.ph[26,4:]=[.18,.3,3510,1210]
        self.ph[22,4:]=[.24,.11,3650,740]
        self.ph[11,:6]=[288,1560,2810,3440,.54,.012]
        self.ph[18,:3]=[746,1270,2540]
        self.ph[13,:3]=[391,2090,2680]
        self.nose=[.22,.63,.87][k%3]
        self.blend=[11,23,18,15][k//3]
        self.base=[4,14,1][k%3]

    def steps(self,ids):
        if ids!=[13]:raise ValueError('status only')
        a,b,c,d,p=[
            (33,41,68,129,84),(16,36,81,121,70),(12,48,78,114,67),
            (26,57,94,153,66),(34,53,60,137,96),(32,63,88,127,83),
            (18,65,73,146,64),(13,47,89,159,54),(26,46,94,133,92),
            (14,42,66,126,112),(31,56,79,152,76),(25,36,60,118,96)
        ][self.k]
        return [(0,38),(26,a),(13,b),(11,c),(18,d),(13,p),(23,47),(22,18),(0,32)]


def explore(page,bundle):
    from measure import ISOLATED,phrase,DEV,cut,signal
    from judge import judge
    out={}
    with judge(bundle) as j:
        for k in range(16):
            engine=Alternative(page,k) if k<4 else Deny(page,k-4)
            rows=[]
            for ref in (['one']+phrase(DEV) if k<4 else ['denied']):
                pcm=engine(ref)
                if ref in ISOLATED:pcm=cut(pcm)
                rows.append([ref,j.transcript(pcm)[0],signal(pcm)[-1]])
            out[k]=rows
            print(k,'|'.join(x[1] for x in rows),flush=True)
    return out
