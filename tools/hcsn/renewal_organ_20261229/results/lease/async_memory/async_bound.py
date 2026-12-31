"""Integer proof over an unbounded ternary input tree. No optimizer needed."""
from fractions import Fraction as F
import math

def need(x,msg):
    if not x:raise ArithmeticError(msg)

# Reading order A0, B0, A62, B62, A63 of layer 0. Symbol order 0,1,idle.
K=(0,64,62,126,63)
W=2**20
LINES=((197394,-291020,-459083,0,-101079,335565),
       (-232341,-402949,112796,291427,-9062,123005))
S=2**80
Q=2**29
ETA=F(1,2**20)  # total disturbance including F64 arithmetic per coordinate per tick
DELTA=(F(1,2500),F(1,20000))
N=6
D=len(K)
def matrices(coeff):
    """Each row contains matrix entries then affine bias. Exact float-to-dyadic lift."""
    maps=[]
    for cs in coeff:
        rows=[]
        for isout in (False,True):
            for j,(da,ra,db,g,rb) in zip((0,62,63),cs,strict=True):
                if j==63 and isout:continue
                if isout:rows.append((j+64,{j:g,j+64:db},rb))
                else:rows.append((j,{j:da},ra))
        rows.sort(key=lambda e:K.index(e[0]))
        R=[[F(row.get(k,0)) for k in K]+[F(b)] for _,row,b in rows]
        need(all(min(x)>=0 and sum(x)<1 for x in R),'positive substochastic')
        maps.append(R)
    return maps
def inverse(maps):
    """Triangular affine inverse in exact rationals."""
    out=[]
    for M in maps:
        a=[]
        for i,row in enumerate(M):
            q=[F(int(i==k))for k in range(D)]+[-row[-1]]
            for j,prev in enumerate(a):
                q=[x-row[j]*p for x,p in zip(q,prev)]
            need(row[i]>0 and not any(row[i+1:-1]),'lower triangular')
            a.append([x/row[i]for x in q])
        out.append(a)
    return out
def fixed(x):
    y=x*S
    need(y==int(y),'exact lifting')
    return int(y)
def cover(matrices,eta):
    """First 18 prefix lengths plus a positively invariant tail in fixed scale."""
    start=([S//2]*D,[S//2]*D)
    def step(box):
        lo,hi=box
        def point(row,x):return sum(u*v for u,v in zip(row[:-1],x))+row[-1]*S
        return ([min(point(M[k],lo)//S for M in matrices)-eta for k in range(D)],
                [max(-((-point(M[k],hi))//S)for M in matrices)+eta for k in range(D)])
    E=[start]
    for _ in range(18):E.append(step(E[-1]))
    for iteration in range(256):
        lo,hi=E[-1];u,v=step((lo,hi))
        if all(x<=a<=b<=y for x,a,b,y in zip(lo,u,v,hi)):break
        E[-1]=([min(i,j)for i,j in zip(lo,u)],[max(i,j)for i,j in zip(hi,v)])
    else:raise ArithmeticError('tail not closed')
    for lo,hi in E:
        need(min(lo)>S//8 and max(hi)<S,'raw ABI')
    need(all(lo[0]*100>58*S for lo,_ in E[1:]),'empty state')
    return E,iteration
def proof_tree(M,E,eta,cls,delta):
    row=LINES[cls]
    nbox=len(E)
    stats={'nodes':0,'branches':0,'leaves':0,'max_depth':0,'age_boxes':nbox}
    def visit(i,p,c,d,h):
        stats['nodes']+=1;stats['max_depth']=max(stats['max_depth'],h)
        # (p*z+c)/d in units W. Reverse one symbol, account for every sign.
        R=M[i]
        c=c*S+sum(x*r[-1]for x,r in zip(p,R))-eta*sum(map(abs,p))
        p=[sum(x*r[j]for x,r in zip(p,R))for j in range(D)]
        d*=S
        target=delta.numerator*W*d*S
        def enough(box):
            lo,hi=box
            v=c*S+sum(x*(l if x>=0 else u)for x,l,u in zip(p,lo,hi))
            return v*delta.denominator>=target
        need(enough(E[0]),'incompatible finite prefix')
        if all(enough(e) for e in E[1:]):
            stats['leaves']+=1
            return
        need(h<18,'prefix split incomplete')
        stats['branches']+=1
        for j in range(3):visit(j,p,c,d,h+1)
    for i in ([1,0,2]if cls==0 else[0,2]):
        sign=1 if i==1-cls else -1
        visit(i,[sign*v for v in row[:-1]],sign*row[-1],1,1)
    return stats
def budgets(inv,eta=ETA,delta=DELTA,n=N,q=Q):
    rows=[r for m in inv for r in m]
    need(max(sum(x!=0 for x in r[:-1])for r in rows)<=2,'sparse')
    # Worst per-coordinate pullback over all three ternary symbols.
    E=[F(1,q)]*D
    bounds=[]
    while len(bounds)<128:
        gap=[d-sum(abs(k)*e for k,e in zip(row,E))/W for row,d in zip(LINES,delta)]
        if min(gap)<=0 or E[0]>=F(3,100):break
        bounds.append((E,gap))
        E=[max(sum(abs(c)*(e+eta)for e,c in zip(E,r))for r in rr)+F(2,q)for rr in zip(*inv)]
    need(len(bounds)>=n,'unstable inverse')
    return dict(maximum_covered_ticks=len(bounds),requested_ticks=n,
        errors_upper_at_last=[math.nextafter(float(v),math.inf)for v in bounds[n-1][0]],
        score_clearance_lower=[math.nextafter(float(min(b[1][j]for b in bounds[:n])),0.)for j in (0,1)])
def quant(inv):
    return [[[round(x*Q)for x in r]for r in m]for m in inv]
def certify(coeff):
    matrices0=matrices(coeff)
    M=[[[fixed(x)for x in r]for r in m]for m in matrices0]
    eta=fixed(ETA);E,t=cover(M,eta)
    inv=inverse(matrices0)
    iq=quant(inv)
    limit=max([Q*sum(map(abs,r))+Q//2 for m in iq for r in m]+[Q*sum(map(abs,r)) for r in LINES])
    need(limit<2**63 and Q*100<2**63,'integer overflow')
    return dict(order=K,scale=Q,W=W,lines=LINES,inverse=iq,accumulator_abs_bound=limit,
       disturbance=str(ETA),margin=list(map(str,DELTA)),tail_first_age=len(E)-1,tail_growth_steps=t,
       nonempty_a0_lower_scaled=str(min(e[0][0]for e in E[1:])),box_scale_log2=80,
       classifier=[proof_tree(M,E,eta,i,DELTA[i])for i in (0,1)],
       budget=budgets(inv),ordinary_f64_budget=budgets(inv,F(1,2**48),n=14))
def peel(x,iq,depth=N):
    """Independent integer reference. Little-endian pair, -1 indicates unresolved."""
    out=cnt=0
    for t in range(depth):
        if 100*x[0]<54*Q:return out
        one,zero=(sum(a*b for a,b in zip(w,(*x,Q)))>=0 for w in LINES)
        i=1 if one else 0 if zero else 2
        if i!=2:
            out+=i<<cnt;cnt+=1
            if cnt==2:return out
        x=[min(Q,max(0,(sum(a*b for a,b in zip(row,(*x,Q)))+Q//2)//Q))for row in iq[i]]
    return -1
