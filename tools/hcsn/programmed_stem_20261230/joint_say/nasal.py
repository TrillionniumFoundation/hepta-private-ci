"""Targeted onset and nasal timing checks on development words only."""
from adjust import Articulate
from edits import variant

# W duration, vowel duration, nasal duration, N frequencies, pressure, W and vowel resonance, blend.
RULES=[
 (66,104,128,289,1530,.35,780,605,1250,15),
 (57,98,100,297,1730,.46,725,628,1190,12),
 (76,87,144,295,1810,.28,647,620,1310,17),
 (74,121,116,327,1900,.42,610,593,1190,18),
 (69,116,130,340,1310,.55,738,603,1330,15),
 (58,93,133,320,1470,.48,723,668,1260,12),
 (73,144,82,304,1240,.44,610,654,1140,16),
 (81,118,99,295,1400,.34,650,690,1280,12),
 (76,120,152,275,1500,.51,630,612,1360,9),
 (73,113,144,307,1750,.42,660,667,1180,11),
 (63,118,96,274,1240,.43,615,670,1290,14),
 (79,103,108,280,1490,.37,636,633,1300,11),
]


class Nasal(Articulate):
    def __init__(self,page,k):
        super().__init__(page,9)
        self.k=k
        w,a,n,n1,n2,p,f2,f,g,blend=RULES[k]
        self.chain=[(9,w),(16,a),(11,n)]
        self.blend=blend
        self.ph[11,:6]=[n1,n2,2740,3610,p,.001]
        self.ph[9,:5]=[302,f2,2340,3410,.45]
        self.ph[16,:3]=[f,g,2460]
        self.nose=[.25,.55,.77,.85,.2,.55,.65,.26,.71,.23,.44,.66][k]
        self.base=[1,7,20,10,-4,5,6,-2,19,18,6,2][k]
        self.gap=[47,50,28,55,48,52,60,39,44,25,27,33][k]
        self.ph[26,4:]=[.15,.34,3810,1100]
        self.ph[5,4:]=[.15,.21,2960,1370]
        self.ph[18,:3]=[747,1225,2450]

    def steps(self,ids):
        seq=[(0,32)]
        for j,i in enumerate(ids):
            if j:seq.append((0,self.gap*(1.5 if j==1 else 1)))
            if i==1:seq+=self.chain
            elif i==13:
                d=[68,47,65,85][self.k%4]
                seq.extend([(26,27),(13,56),(11,d),(18,128),(13,74),(23,32),(22,18)])
            elif i==12:
                seq.extend([(5,87),(19,119),(13,93),(23,47),(22,18)])
            else:seq.extend(super().steps([i])[1:-1])
        return seq+[(0,32)]


def explore(page,bundle):
    from measure import ISOLATED,phrase,DEV,cut,signal
    from judge import judge
    out={}
    with judge(bundle) as j:
        for k in range(len(RULES)):
            e=Nasal(page,k)
            rows=[]
            for ref in ['one','denied','void',phrase(DEV)[0]]:
                pcm=e(ref)
                if ref in ISOLATED:pcm=cut(pcm)
                rows.append([ref,j.transcript(pcm)[0],signal(pcm)[-1]])
            out[k]=rows
            print(k,'|'.join(x[1] for x in rows),flush=True)
    return out
