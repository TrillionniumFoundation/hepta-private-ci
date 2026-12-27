"""Shared, rational projection certificate. NNLS only proposes multipliers."""
from inverse import instance,check,F,HERE,json,np,RADIUS,record,sys,lru_cache
from obstruction import Necessary,BASIS,GRID,UNIT
NODES=(0,1,8,11,12,13,15,20,21,22,31,32)
TICK=512
Q=1<<40

@lru_cache(maxsize=4096)
def T(t):
    assert type(t) is F and 0<=t<=12
    s=p=F(1)
    for j in range(1,65):
        p=p*t/j
        s+=p
    up=s+(p*t/65)/(1-t/66)
    return F((Q*(s-1))//(s+1),Q),F(-((-Q*(up-1))//(up+1)),Q)

def tangent(t):
    lo,hi=T(t)
    return (1-lo**2)/2,hi-t*(1-hi**2)/2

def chart(p,t):
    a,b,c=check(p,t)
    b.update({h:4+int(y) for h,y in c.items()})
    return a,b

class Pair(Necessary):
    def __init__(self,p,t8,t9):
        super().__init__(p,t9)
        states,acts=chart(p,t9)
        other,alt=chart(p,t8)
        for i in NODES:
            h=list(states)[i]
            assert other[h]==states[h] and self.act[i]==acts[h]==alt[h]
        self.lo,self.hi=(v*TICK//GRID for v in self.initial[13])
        assert self.lo==-384 and self.hi==1536

    def slab(self,a,b,cuts):
        assert self.lo<=a<b<=self.hi
        out=[(13,(0,0,0,1),F(a,TICK)),(13,(0,0,0,-1),F(-b,TICK))]
        for j in NODES:
            y=self.act[j]
            def add(v,c=0):
                out.append((j,v,F(c)))
            if y>3:
                s=2*y-9
                add((0,0,0,s))
                for m in self.comp[j]:
                    neg=tuple(-v for v in BASIS[m][:3])
                    add(neg+(F(s,2),))
                    add(neg+(0,),-1)
                    for t in sorted(cuts.get(j,())):
                        slope,off=tangent(F(t,TICK))
                        add(neg+(s*slope,),-off)
                continue
            e=BASIS[y-1]
            add(e)
            for m in self.comp[j]:
                if m!=y-1:
                    add(tuple(r-v for r,v in zip(e,BASIS[m],strict=True)))
            l,r=(a,b) if j==13 else tuple(z*TICK//GRID for z in self.initial[j])
            for sign,left,right in ((-1,-r,-l),(1,l,r)):
                if right>0:
                    u=F(max(0,left),TICK)
                    v=F(right,TICK)
                    k=(T(v)[0]-T(u)[0])/(v-u)
                    add(e[:3]+(-sign*k,),T(u)[0]-k*u)
        return out

    def generate_pair(self,a,b):
        cuts={21:set(),32:set()}
        for _ in range(10):
            rows=self.slab(a,b,cuts)
            mul,z=self.propose(rows)
            if self.exact(rows,mul)>F(43,100):
                return [[a,b,sorted(cuts[21]),sorted(cuts[32]),mul]]
            marks={j:max(0,round(z[j,3]*TICK)) for j in cuts}
            if all(marks[j] in cuts[j] for j in cuts):
                break
            for j,t in marks.items():
                cuts[j].add(t)
        if b-a<=1:
            raise ValueError((a,b))
        m=(a+b)//2
        return self.generate_pair(a,m)+self.generate_pair(m,b)

    def audit(self,proof):
        cursor=self.lo
        lower=[]
        for a,b,c,d,mul in proof:
            assert type(a) is int and type(b) is int and a==cursor
            assert all(type(x) is int for x in c+d)
            cursor=b
            rows=self.slab(a,b,{21:c,32:d})
            v=self.exact(rows,mul)
            assert v>RADIUS**2
            lower.append(v)
        assert cursor==self.hi
        return min(lower)

def audit(mode):
    p,old,batch,g=instance()
    s=Pair(p,batch[8][1],batch[9][1])
    name='separation.json'
    proof=json.loads((HERE/name).read_text()) if mode=='verify' else s.generate_pair(s.lo,s.hi)
    b=s.audit(proof)
    print(record(name,proof,mode),len(proof),float(b),float(b)**.5)
    return b

if __name__=='__main__':
    audit(sys.argv[1])
