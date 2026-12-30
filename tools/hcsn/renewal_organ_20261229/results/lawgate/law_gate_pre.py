"""Preregistered law-constrained NDU V2 test. No data files, model loading, RNG or tuning."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
from math import isqrt
from itertools import product
import json

UPSTREAM='ecbec8d2b56780f706d6e0d5b44fc528086f6700'
BLOB='ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e'
N=65536
ROWS=('root','rE','rV','cE','cV')
CAND=('old','new')
POLICIES=('EE','EV','VE','VV')
TAGS=('11','10','01','00')
M=Q(1);BETA=Q(1,2);C=Q(1,2);L=Q(5,4)
B=Q(1,32);FEE_STEP=Q(1,4096)
UNION=15
DELTA=Q(1,20)
ROUND=1
DELTA_ROUND=DELTA/(ROUND*(ROUND+1))
DP=DC=DELTA_ROUND/2
GRID=1<<64
SCALE=1<<38
OUT=[]
def require(ok,name):
    if not ok:raise ValueError(name)
def test(name,ok):
    OUT.append(dict(name=name,pass_test=bool(ok)))
def text(x):
    return json.dumps(x,default=str,sort_keys=True,separators=(',',':'))
def digest(x):
    return sha256(text(x).encode('ascii')).hexdigest()
def profile():
    thresholds={'old':[16,160,208,64,112],'new':[16,153,176,57,80]}
    w={a:{j:t*(1<<30) for j,t in zip(ROWS,ts)}for a,ts in thresholds.items()}
    return dict(generation='Q38-common-uniform8-v1',upstream=UPSTREAM,
          encoder='observed-rare-or-common',decoder='strict-lt',weights=w,
          policies=POLICIES,clock='two-decisions',actions=ROWS,
          meter='bounded-conditional-mean-v1',support=TAGS,bound=B,
          endpoint=(-1,0),missing='keep-all-confirmed',budget=(DELTA,ROUND,DP,DC,UNION),
          counts=N,radix=GRID,beta=BETA,M=M,rho=1,lam=0)
def fee(j,a):
    f=Q(1,256)if j=='root'else Q(1,128)if j.endswith('E')else Q(1,64)
    return f+(FEE_STEP if a=='new'else 0)
def bit(profile,a,j,u):
    return int((u<<30)<profile['weights'][a][j])
def ptrue(j,a):
    return Q(profile()['weights'][a][j],SCALE)
def theorem_examples():
    # Deterministic rational enclosures, no finite grid in gamma.
    truth=point(Q(1,2),(-M,Q(0)),Q(0))
    sqrt5=radical(Q(5))
    exact=(-sqrt5[1]/8,-sqrt5[0]/8)
    optimum=point(Q(0),(-M,Q(0)),Q(0))
    test('same-law-and-wrong-gain',truth==point(Q(1,2),(-M,Q(0)),Q(0))and
         truth[0]<=exact[1]and exact[0]<=truth[1]and truth[1]<0 and optimum==(0,0))
    q=Q(1,2)
    # -J'(q) = C*(1+beta*(1-2q)/(2*sqrt(1+q(1-q)))).
    # At q=1/2 its radical coefficient vanishes. Loss derivative is affine in gamma.
    test('regularizer-identity',1-2*q==0)
    affine=(C,-Q(1,2)/q+Q(1,2)/(1-q))
    test('all-finite-positive-gamma',affine==(Q(1,2),Q(0)))
    k=(2,3,1);n=10
    p=(Q(7,10),Q(2,10),Q(1,10))
    q=(Q(1,10),Q(6,10),Q(3,10))
    s=(Q(6,10),Q(3,10),Q(1,10))
    lo=tuple(Q(i,n)for i in k)
    tv=lambda a,b:sum(abs(x-y)for x,y in zip(a,b))/2
    d=sum(max(Q(0),x-y)for x,y in zip(lo,q))
    alpha=1-sum(lo);eps=Q(1,10)
    eta=min(M,eps+alpha+d)
    test('pending-geometry',all(sum(x)==1 for x in (p,q,s))and all(x>=y for x,y in zip(s,lo))
         and (d,alpha,eta)==(eps,Q(4,10),Q(6,10))and tv(p,q)==eta and tv(p,s)==eps)
    # V2 appendix A1 and A2. The exact algebraic witnesses are checked independently.
    test('hidden-shared-bit',all(abs(Q(z)-Q(1,2))==Q(1,2)for z in (0,1)))
    def beta_one(x,y):
        q=Q(15,16)
        mu=q*x+(1-q)*y
        a,b=radical(1+q*(1-q)*(x-y)**2)
        return clip((mu+1-b)/2),clip((mu+1-a)/2)
    ref=beta_one(-M,Q(0))
    raw=beta_one(Q(-5,4),Q(1,4))
    projected=beta_one(clip(Q(-5,4)),clip(Q(1,4)))
    test('terminal-domain',ref[0]-raw[1]>Q(1,8)and projected==ref)
    return dict(unchanged=truth,algebraic=exact,optimistic=optimum,true_gain=0,
            derivative_affine_gamma=affine,missing=(d,alpha,eta),appendix=(ref,raw,projected))
def radical(q):
    require(q>=0,'radicand')
    q=Q(q)
    a=isqrt(q.numerator*GRID*GRID//q.denominator)
    lo=Q(a,GRID)
    hi=lo if lo*lo==q else Q(a+1,GRID)
    require(lo*lo<=q<=hi*hi,'sqrt-enclosure')
    return lo,hi
def radius(k,n,delta):
    if not n:return M
    x=(1<<k)*UNION*n*(n+1)/delta
    top=(x.numerator+x.denominator-1)//x.denominator
    log_upper=Q(7*top.bit_length(),10)
    return min(M,radical(log_upper/(2*n))[1])
def clip(x):return max(-M,min(Q(0),x))
def point(p,pair,c):
    a,b=pair
    mu=p*a+(1-p)*b
    lo,hi=radical(1+p*(1-p)*(a-b)**2)
    return clip(C*(mu-BETA*(hi-1)-c)),clip(C*(mu-BETA*(lo-1)-c))
def interval(p,children,c):
    low=tuple(x[0]for x in children);high=tuple(x[1]for x in children)
    return (min(point(z,low,c[1])[0]for z in p),
            max(point(z,high,c[0])[1]for z in p))
def ber(k0,k1,n,e):
    if not n:return Q(0),M
    return max(Q(0),Q(k0,n)-e),min(M,1-Q(k1,n)+e)
def known_trace(case):
    cfg=profile();rows={}
    for j in ROWS:
        n=0 if case=='none'else N
        count={t:0 for t in TAGS}
        if n:
            for u in range(256):
                a=bit(cfg,'old',j,u);b=bit(cfg,'new',j,u)
                count[str(a)+str(b)]+=n//256
        m=0
        if case=='rare' and j=='rE':
            m=count['10'];count['10']=0
        if case=='pending'and j!='root':
            m=n;count=dict.fromkeys(TAGS,0)
        rows[j]=dict(key=digest([cfg,j]),count=count,n=n,m=m,
          confirmed=True,unique_blocks=True,maximum=B,
          cost={a:dict(sum=(n-m)*fee(j,a),unseen=m,peak=fee(j,a)if n>m else Q(0))for a in CAND})
    return dict(profile=cfg,pin=digest(cfg),rows=rows)
def validate(trace):
    cfg=trace['profile']
    require(profile()==cfg and trace['pin']==digest(cfg),'identity')
    require(set(trace['rows'])==set(ROWS),'rows')
    for j,r in trace['rows'].items():
        n=r['n'];m=r['m'];v=r['count']
        require(r['key']==digest([cfg,j]),'row-key')
        require(r['confirmed']is True and r['unique_blocks']is True,'membership')
        require(set(v)==set(TAGS),'support')
        require(all(type(x)is int and x>=0 for x in (*v.values(),m,n))and sum(v.values())+m==n,'totals')
        require(v['01']==0 and (j!='root'or v['10']==0),'nesting')
        require(r['maximum']==B and set(r['cost'])==set(CAND),'cost-contract')
        for a in CAND:
            c=r['cost'][a]
            require(type(c['unseen'])is int and 0<=c['unseen']<=n,'cost-count')
            require(type(c['sum'])is Q and type(c['peak'])is Q
                and 0<=c['peak']<=B and 0<=c['sum']<=(n-c['unseen'])*c['peak'],'cost-bound')
def row_model(r,j,a):
    n=r['n'];m=r['m'];k=r['count']
    i=CAND.index(a)
    fail=sum(k[t]for t in TAGS if t[i]=='1')
    ok=n-m-fail
    eps=radius(2,n,DP);tau=radius(1,n,DC)
    p=ber(fail,ok,n,eps)
    c=r['cost'][a]
    ci=(max(Q(0),c['sum']/n-B*tau),min(B,(c['sum']+B*c['unseen'])/n+B*tau))if n else(0,B)
    q=ptrue(j,a)
    if n:
        d=max(Q(0),Q(fail,n)-q)+max(Q(0),Q(ok,n)-(1-q))
        eta=min(M,eps+Q(m,n)+d)
    else:eta=M
    dc=max(abs(fee(j,a)-v)for v in ci)
    test('true-law-in-row-'+j+a,p[0]<=q<=p[1] and ci[0]<=fee(j,a)<=ci[1])
    return dict(p=p,c=ci,eta=eta,dc=dc)
def policy(a,opt,rows):
    def step(j,children,oracle,prevD):
        row=rows[a][j]
        p=ptrue(j,a);f=fee(j,a)
        bounds=interval(row['p'],children,row['c'])
        exact=interval((p,p),oracle,(f,f))
        err=min(M,C*(prevD+L*row['eta']+row['dc']))
        test('value-enclosure-'+a+opt+j,bounds[0]<=exact[0]<=exact[1]<=bounds[1])
        return dict(bounds=bounds,known=exact,D=err)
    terminal=((-M,-M),(Q(0),Q(0)))
    S=[step(h+b,terminal,terminal,Q(0))for h,b in zip('rc',opt)]
    head=step('root',tuple(z['bounds']for z in S),tuple(z['known']for z in S),max(z['D']for z in S))
    return dict(root=head,rare=S[0],common=S[1])
def event_lower(r,guaranteed):
    if not r['n']:return Q(0)if guaranteed else -M
    n=r['n'];k=r['count'];e=radius(4,n,DP)
    if guaranteed:return max(Q(0),Q(k['10'],n)-e)
    # Without a pathwise implication, an unobserved reverse mismatch cannot be ruled out.
    return max(-M,Q(k['10']-k['01']-r['m'],n)-2*e)
def coupled(trace,opt,rows,guaranteed):
    def extra(j):return rows['new'][j]['c'][1]-rows['old'][j]['c'][0]
    lower=[]
    for h,b in zip('rc',opt):
        j=h+b
        z=event_lower(trace['rows'][j],guaranteed)
        test('paired-effect-support-'+j,z<=ptrue(j,'old')-ptrue(j,'new'))
        lower.append(C*(z-BETA*abs(z)/2-extra(j)))
    p=rows['old']['root']['p'];q=rows['new']['root']['p']
    I=(max(p[0],q[0]),min(p[1],q[1]))
    require(I[0]<=I[1],'incompatible-common-law')
    def centered(x,p):
        return x+sum(w*((s-x)-BETA*abs(s-x))for w,s in zip((p,1-p),lower))
    fee=extra('root')
    best=max(min(centered(x,z)for z in I)for x in lower)
    scalar=C*(min(lower)-fee)
    weighted=C*(best-fee)
    test('never-weaker-than-minimum',weighted>=scalar)
    return dict(leaves=lower,simple=scalar,weighted=weighted,extra_root_fee_break_even=best-fee,
                accept=weighted>0)
def examine(case):
    tr=known_trace(case)
    validate(tr)
    rows={a:{j:row_model(r,j,a)for j,r in tr['rows'].items()}for a in CAND}
    paths={a:{key:policy(a,key,rows)for key in POLICIES}for a in CAND}
    optima={}
    for a in CAND:
        roots=[paths[a][k]['root']for k in POLICIES]
        optima[a]=dict(lower=max(v['bounds'][0]for v in roots),
                       upper=max(v['bounds'][1]for v in roots),known_lower=max(v['known'][0]for v in roots),
                       known_upper=max(v['known'][1]for v in roots))
    comparisons={}
    for key in POLICIES:
        o=paths['old'][key]['root'];n=paths['new'][key]['root']
        prove=(n['known'][0]-o['known'][1],n['known'][1]-o['known'][0])
        gap=n['bounds'][0]-o['bounds'][1]
        model=prove[0]-n['D']-o['D']
        both=coupled(tr,key,rows,True);wide=coupled(tr,key,rows,False)
        test('gain-contained-'+key,max(gap,model,both['weighted'],wide['weighted'])<=prove[1])
        test('true-sign-'+key,prove[0]>0)
        test('new-optimality-band-'+key,
           optima['new']['known_upper']-n['known'][0] <= optima['new']['upper']-n['bounds'][0])
        comparisons[key]=dict(true_interval=prove,separate=gap,model=model,coupled=both,unrestricted=wide)
    return dict(trace=digest(tr),rows=rows,paths=paths,optima=optima,comparison=comparisons)
def refusal():
    def candidate(t):
        t['profile']['weights']['new']['cE']+=1
        t['pin']=digest(t['profile'])
    def unannounced(t):t['rows']['rE']['count']['other']=0
    def reverse(t):
        v=t['rows']['rE']['count'];v['10']-=1;v['01']+=1
    def missing(t):del t['rows']['cV']
    def outside(t):t['rows']['rV']['cost']['new']['peak']=B+Q(1,2**30)
    denial={}
    for k,op,expected in [
        ('different-checkpoint',candidate,'identity'),
        ('unknown-membership',lambda t:t['rows']['root'].update(confirmed=False),'membership'),
        ('duplicate-blocks',lambda t:t['rows']['root'].update(unique_blocks=False),'membership'),
        ('unknown-cost',lambda t:t['rows']['rE'].update(maximum=None),'cost-contract'),
        ('outside-cost',outside,'cost-bound'),
        ('new-result',unannounced,'support'),
        ('reverse-on-nested-pair',reverse,'nesting'),
        ('absent-action',missing,'rows'),
        ('wrong-history',lambda t:t['rows']['root'].update(key='orphan'),'row-key'),
        ('broken-count',lambda t:t['rows']['rE'].update(m=1),'totals')]:
        t=known_trace('complete')
        op(t)
        try:validate(t)
        except ValueError as e:denial[k]=str(e)
        else:denial[k]='INCORRECTLY ACCEPTED'
        test('refuse-'+k,denial[k]==expected)
    return denial
def main():
    OUT.clear()
    examples=theorem_examples()
    cfg=profile()
    test('structural-nesting-all-symbols',all(bit(cfg,'new',j,u)<=bit(cfg,'old',j,u)
          for j in ROWS for u in range(256)))
    test('structural-common-root',all(bit(cfg,'new','root',u)==bit(cfg,'old','root',u)for u in range(256)))
    stages={k:examine(k)for k in ('complete','rare','pending','none')}
    for previous,nextcase in zip(('complete','rare','pending'),('rare','pending','none')):
        s=stages[previous];t=stages[nextcase]
        for a in CAND:
            for k in POLICIES:
                for place in ('rare','common','root'):
                    lo,hi=s['paths'][a][k][place]['bounds']
                    low,high=t['paths'][a][k][place]['bounds']
                    test('nested-'+previous+'-'+a+k+place,low<=lo<=hi<=high)
    full=stages['complete']['comparison'];rare=stages['rare']['comparison']
    test('weak-edit-separate-inconclusive',full['EE']['separate']<=0)
    test('weak-edit-supported',full['EE']['coupled']['weighted']>0)
    test('removing-structural-evidence',full['EE']['unrestricted']['weighted']<=0)
    test('larger-edit-certified',full['VV']['separate']>0)
    test('rare-branch-matters',rare['EE']['coupled']['simple']<=0<rare['EE']['coupled']['weighted'])
    for k in ('pending','none'):
        test('abstain-'+k,all((v['coupled']['weighted']<=0 and v['separate']<=0 and v['model']<=0)
                   for v in stages[k]['comparison'].values()))
    test('zero-data-simplex',all(z['p']==(0,1)and z['c']==(0,B)
         for r in stages['none']['rows'].values()for z in r.values()))
    edge=full['EE']['coupled']
    test('break-even-is-not-positive',edge['weighted']-C*edge['extra_root_fee_break_even']==0)
    denied=refusal()
    return dict(source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),bound=cfg,
                examples=examples,pins=denied,stages=stages,checks=OUT,passed=all(x['pass_test']for x in OUT))
if __name__=='__main__':
    receipt=main()
    print(json.dumps(receipt,sort_keys=True,default=str,indent=1))
    if not receipt['passed']:raise SystemExit(1)
