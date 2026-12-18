"""A most powerful private one-bit test of a positive margin among four signed votes."""
from privacy import *
ALPHA=F(1,20)
def power(s,a,level=ALPHA):
    # Null S<=0. Neighbouring integer margins differ by one. All operations exact.
    if abs(s)>SLOTS or not 0<a<1 or not 0<level<=F(1,2):raise ValueError('domain')
    if s<=0:return level*a**(-s)
    p=level
    for _ in range(s):p=min(p/a,1-a*(1-p))
    return p

def margin(v):
    return sum(slots(v))

class Schedule:
    """One fixed curator and four slots. The caller must persist and serialize state.
    Public output is one bit at each scheduled time. Local administrative state is private.
    """
    def __init__(self,d=64,repeats=4):
        if d not in DEN or repeats not in (1,2,4,8,16,32,64):raise ValueError('plan')
        self.a=F(d-1,d)**(MAX//repeats)
        self.level=ALPHA/repeats
        self.repeats=repeats
        self.log=[]
        self.withdrawn=set()
    def exit(self,slot):
        if slot not in range(4):raise ValueError('slot')
        self.withdrawn.add(slot)
    def publish(self,k,v):
        if k in range(len(self.log)):return self.log[k]
        if k!=len(self.log) or k>=self.repeats:raise ValueError('closed')
        v=tuple(0 if i in self.withdrawn else x for i,x in enumerate(v))
        p=power(margin(v),self.a,self.level)
        bit=coin(p)
        self.log.append(bit)
        return bit

def curve():
    c,_=load()
    pub=Public()
    v=tuple(map(int,pub.votes(c)))
    pay=pub.test(pub.rules)
    out={}
    for d in DEN:
        a=odds(d)
        r={}
        for h in [1,2,4,8]:
            plan=Schedule(d,h)
            assert plan.a**h==a and plan.level*h==ALPHA
            p={s:power(s,plan.a,plan.level) for s in range(-4,5)}
            s=margin(v)
            certified=tail(threshold(plan.a,plan.level)-s,plan.a)
            assert p[s]>=certified
            row=dict(margin=s,per_round=[round(float(p[z]),10) for z in range(-4,5)],
                     exact_numerator=p[s].numerator,exact_denominator=p[s].denominator,
                     geometric=round(float(certified),10))
            for label,idx in [('clean',1),('extra',3)]:
                x,y=map(int,pay[:,0,idx])
                row[label]=round(float(x+(y-x)*p[s]),8)
            r[h]=row
        out[d]=r
    return out

if __name__=='__main__':
    print(json.dumps(curve(),indent=2,sort_keys=True))
