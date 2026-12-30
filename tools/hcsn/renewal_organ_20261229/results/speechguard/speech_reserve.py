"""Keep a positive verified margin while asking more questions.
No per-row labels or future outcome counts enter the live-state rule.
"""
from math import comb
from fractions import Fraction as F
from speech_policy import QUERY,check
from speech_guard import certify_verified

def decide(n,cap,q,x):
    """Starting a run presumes the head has not yet been paid at q=0.
    Before paying, forbid starts that cannot possibly yield strict profit.
    """
    check(all(type(i) is int for i in (n,cap,q,x)) and 0<=x<=q<=cap<=n and n>0,'state')
    m=100*x-n-QUERY*q
    if m>0:
        if q==cap or m<=QUERY:return 'KEEP'
    elif m+(100-QUERY)*(cap-q)<=0:
        return 'REVERT' if q else 'DO_NOT_START'
    return 'ASK'

def run(n,cap,feed):
    """Consumes only boolean replies. No output dispatch. Missing replies are charged."""
    it=iter(feed);q=x=0
    while True:
        status=decide(n,cap,q,x)
        if status!='ASK':
            net=0 if status=='DO_NOT_START' else (100*x if status=='KEEP' else 0)-n-QUERY*q
            return dict(status=status,q=q,x=x,net_hundredths=net)
        a=next(it,None)
        q+=1
        if type(a) is not bool:
            return dict(status='INCOMPLETE',q=q,x=x,net_hundredths=-n-q*QUERY)
        x+=int(a)

def evaluate(n,D,W,cap):
    """Uniform random permutation. W is accessed only in the offline evaluator."""
    check(0<=W<=D<=n and 0<=cap<=D,'population')
    den=comb(D,W)
    states={0:1}
    total=success=asked=profits=0
    for q in range(cap+1):
        nxt={}
        for x,weight in states.items():
            status=decide(n,cap,q,x)
            if status=='ASK':
                if W>x:nxt[x+1]=nxt.get(x+1,0)+weight
                if D-W>q-x:nxt[x]=nxt.get(x,0)+weight
                continue
            count=weight*comb(D-q,W-x)
            total+=count
            success+=count*(status=='KEEP')
            asked+=count*q
            margin=0 if status=='DO_NOT_START' else (100*x if status=='KEEP' else 0)-n-q*QUERY
            profits+=count*margin
        states=nxt
    check(not states and total==den,'probability conservation')
    return dict(p=F(success,den),expected_q=F(asked,den),net=F(profits,100*den),
                guaranteed_optimal_for_preserving_passage=(100*(W-cap+1)>QUERY*(D-cap+1)))

def audit():
    from itertools import product
    paths=0
    count=0
    for D in range(1,9):
        for n in (41,97,175):
            for cap in range(1,D+1):
                leaves={w:[0,0,0,0] for w in range(D+1)}
                for seq in product([False,True],repeat=D):
                    x=run(n,cap,seq)
                    good=any(100*sum(seq[:q])>n+q*QUERY for q in range(1,cap+1))
                    check(good==(x['status']=='KEEP'),'pathwise positivity')
                    t=leaves[sum(seq)]
                    t[0]+=1;t[1]+=good;t[2]+=x['q'];t[3]+=x['net_hundredths']
                    paths+=1
                for w,(d,g,q,m) in leaves.items():
                    z=evaluate(n,D,w,cap)
                    check(z['p']==F(g,d) and z['expected_q']==F(q,d) and z['net']==F(m,100*d),'cash balance')
                    count+=1
    return dict(paths=paths,counts=count)
