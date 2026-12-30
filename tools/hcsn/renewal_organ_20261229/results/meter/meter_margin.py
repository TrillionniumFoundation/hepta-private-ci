"""Local minimax filter plus explicit non-random 192-step witness and new roots."""
from pathlib import Path
import sys,collections
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from meter_score import q,e,path,answerer,need
from meter_repeat import schedule
def compute():
    local=[(x,v[3]) for x,v in q.TABLE.items() if q.p.local('icons',q.ID,x)]
    need(len(local)==22,'1+21')
    return {p:min(q.TABLE[tuple(p[j] for j in x)][0]-hi for x,hi in local) for p in q.TABLE}

class Margin(q.Meter):
    def __init__(self,d,start,values):
        super().__init__(d,start,'bank')
        self.values=values
    def begin(self):
        a=super().begin()
        if self.d=='icons' and a!=self.b and (self.b or self.values[self.parent]<=0):
            self.veto+=1
            self.pending=self.b
        return self.pending

def test(d,start,rows,values):
    baseline,_=path(d,start,rows,'prior')
    bank,_=path(d,start,rows,'bank')
    m=Margin(d,start,values)
    gain=extra=true=false=protected=0
    support=[]
    for ti,((target,flips),b,k) in enumerate(zip(rows,baseline,bank,strict=True)):
        parent=m.parent
        a=m.begin()
        child,n=q.drive(d,parent,a,answerer(d,target,flips[a]))
        need(child==target,'coverage')
        y=m.finish(child,n)
        if a!=b[1]:
            if a==y:
                true+=1
                edge=values[parent] if d=='icons' else 5 if y else 1
                need(b[0]-n>=edge>0,'price support')
                protected+=edge
            else:false+=1
        gain+=b[0]-n
        extra+=b[0]-k[0]
        if b[1]!=k[1]:support.append([ti,b[1],b[0],k[0],b[0]-k[0],b[0]-n])
    return dict(calls=sum(v[0]for v in baseline),bank=extra,margin=gain,
                accepted_true=true,accepted_false=false,conditional_floor=protected,
                veto=m.veto),support

def challenge():
    # Fixed for all controllers and independent of their choices. One error clock per potential arm.
    I=q.ID
    R=(5,4,2,3,1,0,6)
    C=(6,1,2,3,4,5,0)
    P=tuple(C[R.index(i)] for i in I)
    even=[R,R,I,I,R,I,R,I,R,I]+[I]*6
    odd=[I,P,P,C]+[I]*6+[R,I]*3
    rows=[]
    p=I
    for j in range(12):
        b=j%2
        pattern=[b,1-b,b,1-b]+[b]*6+[1-b]*6
        for i,t in enumerate((odd if b else even)):
            need(q.p.local('icons',p,t)==pattern[i],'same grammar')
            flips=((7,1) if b else (2,1)) if i==3 else ((2,2) if b else (6,1)) if i==4 else (0,0)
            rows.append((t,flips))
            p=t
    return I,rows

def main():
    q.install()
    values=compute()
    setup=collections.Counter(values.values())
    results={}
    for d in e.DOMAINS:
        for f in e.FAMILIES:
            agg=collections.Counter()
            gains=[]
            for i in range(e.N):
                start,rows=e.cases('margin8',d,f,i)
                r,_=test(d,start,rows,values)
                if f=='mimic':
                    need(r['accepted_false']==0 and r['margin']>=r['conditional_floor'],'grammar')
                    if d=='level':need(r['margin']>=30,'pair guarantee')
                gains.append([r['bank'],r['margin']])
                agg.update(r)
            results[d+'/'+f]=dict(totals=agg,gains=gains)
    witness,support=test('icons',*challenge(),values)
    need(witness['bank']<0 and witness['margin']==0,'red team')
    return dict(edges=setup,eligible_parents=sum(v>0 for v in values.values()),witness=witness,support=support,
            proofs=[q.g.simulate(q.ID,a,t) for t in (q.ID,q.ID[::-1]) for a in (0,1)],results=results)
if __name__=='__main__':print(e.code(main()).decode())
