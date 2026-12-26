"""Occupation before and after one predetermined source change. No replay or scores."""
from fractions import Fraction as Q
from functools import lru_cache
from itertools import accumulate

from ..student_teacher_recovery import model as r
from ..student_teacher_ambiguous import verify as audit

a,f,G,check=r.a,r.f,r.G,r.check
d=f.f.d
R,S,E,T=a.R,a.S,a.E,a.T
KINDS=audit.NAMES
ZERO=r.ZERO


def survival(row,c,reverse):
    # Forward masses under the prefix, backward survival from the suffix.
    # At y=0 the entire reset tail is grouped before division.
    check(0<=(loss:=S-sum(row))<=len(row) and 1<=c<=R)
    kernel=row[R-c+1:R+c]
    tail=list(reversed(list(accumulate(reversed(row)))))+[0]
    x=[S]*c if reverse else [S]+[0]*(c-1)
    out=[x]
    if not reverse:
        kernel=kernel[::-1]
    for j in range(31):
        full=d.mul(kernel,x)
        center=full[c-1:2*c-1]
        if reverse:
            nxt=[(v+x[0]*tail[R+i+1])//S for i,v in enumerate(center)]
            check(nxt[0]<=x[0] and all(v<=u for u,v in zip(nxt,nxt[1:])))
        else:
            nxt=[sum(v*tail[R+i] for i,v in enumerate(x))//S]+[v//S for v in center[1:]]
            check(sum(nxt)<=sum(x))
        x=nxt
        out.append(x)
    return out,loss


def transition(masses,values,elapsed,used):
    check(0<=used<=elapsed<=31)
    x,loss1=masses
    y,loss2=values
    A,B=x[used],y[elapsed-used]
    z=sum(p*q for p,q in zip(A,B,strict=True))
    # No floor on the scalar product. Forward rounding loses <= width/S per step,
    # backward rounding <= 1/S on each value. Substochastic kernels are contractions.
    gap=(used*(loss1+len(A))+(elapsed-used)*(loss2+1))
    return f.span((max(0,Q(z,S*S)-elapsed*E),min(1,Q(z,S*S)+Q(gap,S)+elapsed*E)))


def hits(policy,rows,cutoff):
    m=cutoff
    check(1<=m<=9 and len(rows)==m)
    seq=rows+[rows[-1]]*(16-m)
    yes,no,lost=d.trace(policy,a.K,seq)
    fee=sum(min(i,m)*(x+y) for i,(x,y) in enumerate(zip(yes,no,strict=True)))
    cost=f.span((max(0,Q(fee,S)-m*16*E),min(m,Q(fee+lost*m,S)+m*16*E)))
    arrivals=[f.span((max(0,Q(x,S)-16*E),min(1,Q(x+lost,S)+16*E))) for x in yes[1:m+1]]
    return arrivals,cost


def verification(early,early_tail,late_tail,rule):
    mode,s,left,right=rule
    check(mode==a.WINDOW and -R<=left<right<=R)
    one=early_tail[right+R]
    another=early_tail[left+R]-one
    both=sum(early[j+R]*late_tail[a.index(s-j)] for j in range(left,right))
    return a.wrap(Q(one,T),E),a.wrap(Q(another,T),E),a.wrap(Q(both,T*T),2*E)


def recovery_credit(openings,cut,probability):
    check(0<=cut<=32)
    before=after=ZERO
    for p,mass in enumerate(openings[2:],2):
        for elapsed in range(31-p):
            # The physical position is two past the last verification plus elapsed.
            physical=p+2+elapsed
            use=min(elapsed,max(0,cut-p))
            live=probability(elapsed,use)
            if physical<=cut:
                before=f.add(before,f.product(mass,live))
            else:
                after=f.add(after,f.product(mass,live))
    return before,after


class Changes:
    def __init__(self,table,totals,rows):
        self.table=table
        self.rows=rows
        self.totals=totals
        self.tail=a.read(totals)

    @lru_cache(None)
    def vectors(self,source,c,reverse):
        return survival(self.rows[source],c,reverse)

    @lru_cache(None)
    def probability(self,first,last,c,elapsed,use):
        x=self.vectors(first,c,False)
        y=self.vectors(last,c,True)
        return transition(x,y,elapsed,use)

    @lru_cache(None)
    def trace(self,order):
        return hits(self.table,[self.rows[i] for i in order],len(order))

    @lru_cache(None)
    def pair(self,i,j,rule):
        return verification(self.totals[i],self.tail[i],self.tail[j],rule)

    @lru_cache(None)
    def admission(self,order,rule):
        m=len(rule)
        check(len(order)==m+2)
        arrivals,fee=self.trace(order[:m])
        stats=[self.pair(order[t],order[t+1],gate) for t,gate in enumerate(rule,1)]
        return r.arrivals((arrivals,[fee]*m),stats)

    def start(self,old,new,point,rules):
        order=tuple(old if t<point else new for t in range(len(rules)+2))
        return self.admission(order,tuple(map(tuple,rules)))

    def eligibility(self,item,old,new,cut):
        openings=self.start(old,new,cut,item["first"])
        if item["mode"]==r.REJECTED:
            return r.complement(openings["opening"])
        check(item["mode"]==r.RETIRED)
        remain=ZERO
        for p,mass in enumerate(openings["times"][2:],2):
            n=31-p
            cont=self.probability(old,new,item["life"]["cap"],n,min(n,max(0,cut-p)))
            remain=f.add(remain,f.product(mass,cont))
        return r.complement(remain)

    @lru_cache(None)
    def next_leg(self,old,new,cut,rules):
        entry=self.start(old,new,cut,rules)
        p=lambda n,u:self.probability(old,new,r.CAP,n,u)
        before,after=recovery_credit(entry["times"],cut,p)
        cost=dict(pilot=entry["pilot"],verify=entry["verify"],extra=entry["extra"],wait=entry["opening"])
        sent=a.add(*cost.values(),before,after)
        return dict(**cost,before=before,after=after,active=f.add(before,after),sent=sent)

    def integral(self,item,old,new,cut):
        check(0<=cut<=64)
        chance=self.eligibility(item,old,new,min(cut,32))
        after=self.next_leg(old,new,max(cut-32,0),tuple(map(tuple,item["second"])))
        added={k:f.product(chance,v) for k,v in after.items()}
        if cut<=35:
            check(added["before"]==ZERO)
        if cut==64:
            check(added["after"]==ZERO)
        if cut in (0,64):
            stored=item["laws"][KINDS[new if cut==0 else old]]
            audit.fits(stored["eligible"],chance)
            for k in (*("pilot","verify","extra","wait"),"active","sent"):
                audit.fits(stored["added"][k],added[k])
        if cut==32 and old>=2 and new<2:
            audit.fits(item["additional"][KINDS[old]+"_to_"+KINDS[new]],added["active"])
        return dict(eligible=chance,conditional=after,added=added)
