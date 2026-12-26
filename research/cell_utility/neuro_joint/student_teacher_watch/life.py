"""A bounded run of admitted panels with a reflected integer score. No hidden identities."""
from fractions import Fraction as Q

from ..student_teacher_likelihood import stress as s

t,d,S,check=s.t,s.d,s.S,s.check


def tails(row,c):
    # State y=-x. Next y=max(0,y-j) unless it reaches c, which ends the run.
    check(c>=1 and len(row)%2==1 and min(row)>=0 and sum(row)<=S)
    radius=len(row)//2
    total=0
    upper=[0]*c
    for y in range(radius-1,-1,-1):
        total+=row[radius+y+1]
        if y<c:
            upper[y]=total
    r=min(c-1,radius)
    return row[radius-r:radius+r+1],r,upper


def backward(row,c,n):
    # v_m[y] is the lower probability of continued activity after m more reports.
    check(n>=1)
    p,r,above=tails(row,c)
    unit=S-sum(row)+1
    v=[S]*c
    result=[]
    for m in range(n):
        result.append((v[0],min(S,v[0]+m*unit)))
        if m+1<n:
            dot=d.mul(v,p)
            v=[(dot[r+j]+v[0]*above[j])//S for j in range(c)]
            check(v[0]<=result[-1][0] and all(w>=z for w,z in zip(v,v[1:])))
    return result


def forward(row,c,n):
    # Propagate the active states in the opposite direction, keeping the whole jump array.
    check(c>=1 and n>=1 and len(row)%2==1 and min(row)>=0 and sum(row)<=S)
    radius=len(row)//2
    mass=[S]+[0]*(c-1)
    result=[]
    for m in range(n):
        value=sum(mass)
        result.append((value,min(S,value+m*(S-sum(row)+c))))
        if m+1<n:
            moved=d.mul(mass,row[::-1])
            mass=[sum(moved[:radius+1])//S]+[v//S for v in moved[radius+1:radius+c]]
            check(len(mass)==c and sum(mass)<=value)
    return result


def survival(pairs,eps):
    # The first admitted panel is always active. Later overlap costs at most m*eps.
    values=[]
    for m,(lower,upper) in enumerate(pairs):
        check(0<=lower<=upper<=S)
        values.append((max(Q(0),Q(lower,S)-m*eps),min(Q(1),Q(upper,S)+m*eps)))
    return values


def total(row,n):
    check(0<=n<=len(row))
    return tuple(sum((pair[j] for pair in row[:n]),Q(0)) for j in (0,1))


def exact(n,cap):
    return [(Q(m<cap),)*2 for m in range(n)]


def exposure(trace,survive,length,repeats,eps):
    accepted,rejected,missing=trace
    check(sum(accepted)+sum(rejected)+missing==S)
    check(accepted[0]==rejected[0]==0 and len(accepted)==s.M+1)
    check(length>s.M and len(survive)>=length-1 and repeats*length==s.N)
    max_pilots=s.M
    positive=sum(accepted)
    test=sum(m*(a+r) for m,(a,r) in enumerate(zip(accepted,rejected,strict=True)))
    def stretch(lo,hi,cap):
        lower=max(Q(0),lo/S-cap*max_pilots*eps)
        upper=min(Q(cap),(hi+missing*cap)/S+cap*max_pilots*eps)
        check(0<=lower<=upper<=cap)
        return lower,upper
    p=stretch(Q(positive),Q(positive),1)
    duration=[total(survive,length-i) for i in range(1,max_pilots+1)]
    active=stretch(*(sum(v*pair[j] for v,pair in zip(accepted[1:],duration,strict=True))
                     for j in (0,1)),length-1)
    pilot=stretch(Q(test),Q(test),max_pilots)
    return dict(declare=tuple(1-(1-u)**repeats for u in p),
                active=tuple(repeats*u for u in active),pilot=tuple(repeats*u for u in pilot),
                sent=tuple(min(s.N,repeats*(u+v)) for u,v in zip(pilot,active,strict=True)))


def both(row,c,n):
    cold=backward(row,c,n)
    warm=forward(row,c,n)
    check(all(max(u[0],v[0])<=min(u[1],v[1]) for u,v in zip(cold,warm,strict=True)))
    return cold,max(u[1]-u[0] for u in cold),max(v[1]-v[0] for v in warm)
