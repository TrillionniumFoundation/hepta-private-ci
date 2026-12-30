"""Exhaustive integer cross-checks, counterexamples, and HIA v9 integration. No corpus."""
from pathlib import Path
import ctypes as C
import hashlib, json, random, statistics, sys, time
from fractions import Fraction
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from temporal_editor import Editor,form,WORDS,U,N,check,weight,bounded
DUAL='7a0a37d7f62bfbcbd0bacd2476a365e729cd2943394bb4a1734f54102bb981c0'
A=tuple(range(N))
PRICE=tuple(range(1,13))
PARENT=(6,2,2,2,6,2,4,2,2,-8,10,-15)
CHILD=tuple(w+6 for w in PARENT)
ADMISSION=(-2,-2,4,4,-4,4,0,-4,-4,-4,-4,0)
POS=(2156,2158,2093)
NEG=(2124,2048,2088,2668,2600)
FEASIBLE='e73f9a22a93273c84feb3f777c4257d3e398a5820520812cf43f073d54769a79'
def digest(b):return hashlib.sha256(b).hexdigest()

class Dual:
    def __init__(self,path):
        path=Path(path).resolve()
        check(sys.byteorder=='little' and C.sizeof(C.c_void_p)==8 and digest(path.read_bytes())==DUAL)
        self.lib=C.CDLL(str(path))
        self.fn=self.lib.dual
        self.fn.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t]
        self.fn.restype=U
    def run(self,parent,child,gate,tokens,*,bias=(0,0,-5)):
        """Return (address, routed score, admission score) per adjacent input pair."""
        check(len(parent)==len(child)==len(gate)==12 and len(bias)==3 and 2<=len(tokens)<=131033)
        packet=[]
        for b,w in zip(bias,(parent,child,gate),strict=True):packet.extend(map(weight,(b,*w)))
        packet.extend(bounded(t,0,63)for t in tokens)
        s=(U*len(packet))(*packet)
        t=(U*(len(tokens)-1))()
        check(self.fn(s,C.sizeof(s),t,C.sizeof(t))==0)
        return [(x&4095,((x>>12)&1048575)-13*32768,(x>>32)-13*32768)for x in t]

def cycle():
    """Every ordered pair from 0..63 exactly once as overlapping consecutive symbols."""
    nxt=[0]*64
    stack=[0]
    out=[]
    while stack:
        i=stack[-1]
        if nxt[i]<64:stack.append(nxt[i]);nxt[i]+=1
        else:out.append(stack.pop())
    out.reverse()
    assert len(out)==N+1 and out[0]==out[-1]
    assert sorted(a+64*b for a,b in zip(out,out[1:]))==list(A)
    return tuple(out)
TOKENS=cycle()
def dot(w,x,bias=0,bipolar=False):
    return bias+sum(v if x>>j&1 else -v if bipolar else 0 for j,v in enumerate(w))
def choose(w,v,m):
    return tuple((v if m>>j&1 else w)[j]for j in range(12))
def fee(m,cost=PRICE):
    return sum(t for j,t in enumerate(cost)if m>>j&1)
def full_scores(e,w,bias=0,bipolar=False):
    expected=[dot(w,x,bias,bipolar)for x in A]
    seq=e.temporal(w,TOKENS,bias=bias,bipolar=bipolar)
    assert seq==[(x,expected[x])for x in (i+64*j for i,j in zip(TOKENS,TOKENS[1:]))]
    restarted=[]
    for i in range(0,N,37):restarted.extend(e.temporal(w,TOKENS[i:i+38],bias=bias,bipolar=bipolar))
    assert restarted==seq
    return expected

def resolve(w,targets,protected,bias,bipolar):
    out=dict(targets)
    for x,margin in protected.items():
        v=dot(w,x,bias,bipolar)
        assert v and x not in out
        out[x]=(1 if v>0 else -1,margin)
    return out

def independent(w,v,c,targets,protected,*,bias=0,bipolar=False):
    """Direct exhaustive evaluation. No min-plus recursion or hidden native storage."""
    constraints=resolve(w,targets,protected,bias,bipolar)
    def table(off):
        return [[sum((v if u>>j&1 else w)[off+j]*(1 if x>>j&1 else -int(bipolar))
                     for j in range(6)) for u in range(64)]for x in range(64)]
    L,R=table(0),table(6)
    slack=[10**9]*N
    witness=[None]*N
    for x,(s,mu)in sorted(constraints.items()):
        part=[s*v for v in L[x&63]]
        for high,top in enumerate(R[x>>6]):
            fixed=s*(top+bias)-mu
            k=high*64
            for delta in part:
                val=fixed+delta
                if val<slack[k]:slack[k]=val;witness[k]=x
                k+=1
    return tuple(slack),tuple(witness),tuple(fee(i,c)for i in A)
def verify_cert(w,v,c,targets,protected,*,bias=0,bipolar=False,proof):
    """Independent proof of optimum (all ties) or infeasibility, only 4096 short witnesses.
    Does not need a HIA engine or a trusted per-mask feasibility bitmap.
    """
    req=resolve(w,targets,protected,bias,bipolar)
    def value(m,x):
        s,mu=req[x]
        return s*dot(choose(w,v,m),x,bias,bipolar)-mu
    opt=proof['optimal']
    check(tuple(sorted(set(opt)))==tuple(opt) and all(i in A for i in opt))
    bound=fee(opt[0],c)if opt else sum(c)+1
    check(len(proof['address'])==N)
    for i in opt:
        check(fee(i,c)==bound and all(value(i,x)>=0 for x in req))
    for m in A:
        if m not in opt and fee(m,c)<=bound:
            x=proof['address'][m]
            check(x in req and value(m,x)<0)
    return bound if opt else None

def solve(e,case,*,full=False,attach=False):
    w,v,c,T,P,b,bi=case
    args=dict(bias=b,bipolar=bi)
    result=e.propose(w,v,c,T,P,**args)
    slack,witness,cost=independent(w,v,c,T,P,**args)
    assert slack==result['slack'] and witness==result['address'] and cost==result['cost']
    ok=[m for m in A if slack[m]>=0]
    best=min((cost[m]for m in ok),default=None)
    winners=[m for m in ok if cost[m]==best]
    assert tuple(winners)==result['optimal'] and tuple(ok)==result['feasible']
    assert verify_cert(w,v,c,T,P,**args,proof=result)==best
    selected=winners[0]if winners else 0
    assert result['weights']==choose(w,v,selected)and result['restore']==tuple(w)
    if full:
        parent=full_scores(e,w,b,bi)
        child=full_scores(e,result['weights'],b,bi)
        rollback=full_scores(e,result['restore'],b,bi)
        assert parent==rollback
        if winners:
            for x,(s,mu)in resolve(w,T,P,b,bi).items():assert s*child[x]>=mu
        else:assert parent==child
    summary={k:result[k]for k in ('accepted','mask','minimum_cost','optimal','weights','restore',
        'feasible_sha256','request_sha256','receipt_sha256')}
    summary.update(feasible=len(ok),checks=len(T)+len(P),
         old_slack=slack[0],old_worst=witness[0],selected_slack=slack[selected],selected_worst=witness[selected])
    if attach:summary['address']=witness
    return summary,result

def maincase(floor=1,neg=NEG):
    p={x:(-dot(PARENT,x) if floor=='original'else floor) for x in neg}
    return PARENT,CHILD,PRICE,{x:(1,1)for x in POS},p,0,False
def context():
    # Lattice domains. These are address predicates, not claims about data distributions.
    s=tuple(x for x in A if (x&3216)==2048)
    hi=tuple(x for x in A if x&2048)
    weak=tuple(x for x in s if not (x&1)or not(x&2 or x&64))
    assert len(s)==256 and len(hi)==2048 and len(weak)==160
    assert max(dot(PARENT,x)for x in weak)==-1
    return dict(causal=s,high=hi,full=A),weak
def bit_sum(i,j):return tuple(((i>>k)&1)+((j>>k)&1)for k in range(12))

def support(P,K):
    """Smallest weighted and smallest cardinality projection separating the two finite sets."""
    differences=sorted({p^k for p in P for k in K},key=int.bit_count)
    feasible=[m for m in A if all(m&d for d in differences)]
    minimum=min(map(fee,feasible))
    size=min(map(int.bit_count,feasible))
    return dict(price=minimum,bits=size,masks=[m for m in feasible if fee(m)==minimum])
def joint(e,d):
    report={}
    cases,weak=context()
    old=full_scores(e,PARENT)
    main,result=solve(e,maincase(),full=True,attach=True)
    assert main['feasible']==704 and main['feasible_sha256']==FEASIBLE and main['optimal']==(4,)
    assert result['weights']==(6,2,8,2,6,2,4,2,2,-8,10,-15)
    report['eight']=main
    s,r=solve(e,maincase(neg=NEG[:-1]))
    assert s['feasible_sha256']==FEASIBLE
    report['seven']=s
    # One corrupted lower-cost counterexample is sufficient to invalidate the proof.
    bad=dict(optimal=result['optimal'],address=list(result['address']))
    bad['address'][0]=2048
    try:verify_cert(*maincase()[:5],proof=bad)
    except ValueError:pass
    else:raise AssertionError('tampered certificate')
    report['tamper_rejected']=True
    report['floors']={}
    for mu in [2,3,4,5,6,7,8,'original']:
        report['floors'][str(mu)]=solve(e,maincase(mu))[0]
    assert not report['floors']['original']['accepted']
    stronger=maincase(neg=(*NEG,2412))
    report['extra_protect']=solve(e,stronger,full=True,attach=True)[0]
    assert not report['extra_protect']['accepted']
    report['scores']={x:[old[x],dot(result['weights'],x)]for x in (*POS,*NEG,2412,2351,2095)}
    assert bit_sum(2156,2351)==bit_sum(2412,2095) and old[2351]>0 and max(old[2412],old[2095])<0
    assert bit_sum(2156,2093)==bit_sum(2092,2157)
    roots=[m for m in result['feasible']if not any(a!=m and a&m==a for a in result['feasible'])]
    assert roots==[4,8,32,65,2048]
    assert all(any(m&r==r for r in roots)for m in result['feasible'])
    for domain,X in cases.items():
        blocks={}
        domains={}
        # The 704 candidate pool reduces to five inclusion-minimal masks. Supersets
        # strictly increase primary price and can only enlarge unwanted positive flips.
        for m in roots:
            w=choose(PARENT,CHILD,m)
            scores=full_scores(e,w)
            unwanted=[x for x in X if x not in POS and old[x]<=0<scores[x]]
            sep=support(POS,unwanted)
            blocks[str(m)]=dict(off_target=len(unwanted),primary_fee=fee(m),
                guard_projection=sep,joint_lower=fee(m)+sep['price'])
            domains[m]=unwanted
        best=min(v['joint_lower']for v in blocks.values())
        minimum=min(v['guard_projection']['bits']for v in blocks.values())
        assert best==(25 if domain=='causal'else 48)
        assert minimum==(5 if domain=='causal'else 8)
        gates={}
        for m in roots:
            if blocks[str(m)]['joint_lower']>best:continue
            unwanted=domains[m]
            case=((0,)*12,ADMISSION,PRICE,{x:(1,1)for x in POS},{x:1 for x in unwanted},-5,False)
            gate,sol=solve(e,case,full=True)
            assert gate['minimum_cost']+fee(m)==best
            assert list(gate['optimal'])==blocks[str(m)]['guard_projection']['masks']
            alt=choose(PARENT,CHILD,m)
            final=d.run(PARENT,alt,sol['weights'],TOKENS)
            rolled=d.run(PARENT,PARENT,sol['restore'],TOKENS)
            assert len(final)==len(rolled)==N
            combined={}
            for i,((x,y,g),(xr,yr,gr))in enumerate(zip(final,rolled,strict=True)):
                assert x==xr==TOKENS[i]+64*TOKENS[i+1]
                assert gr==-5 and yr==old[x]
                assert g==dot(sol['weights'],x,-5)
                assert y==(dot(alt,x)if g>0 else old[x])
                combined[x]=(y,g)
            assert sorted(combined)==list(A)
            flips=[x for x in X if (old[x]>0)!=(combined[x][0]>0)]
            assert set(flips)==set(POS)
            gate.update(actual_changed=flips,raw_score_changes=sum(old[x]!=combined[x][0]for x in X),
                        gate_positives=sum(combined[x][1]>0 for x in X),
                        negative_margin=min(abs(combined[x][0]) for x in X),
                        outside_flips=sum((old[x]>0)!=(combined[x][0]>0)for x in A)-len(POS),
                        joint_cost=fee(m)+gate['minimum_cost'])
            gates[str(m)]=gate
        assert sorted(map(int,gates))==[4,8,32]
        report[domain]=dict(size=len(X),old_positive=sum(old[x]>0 for x in X),minimal=blocks,
             joint_cost=best,minimum_inputs=minimum,native=gates)
    report['two_weak_sets']=dict(size=len(weak),maximum=max(old[x]for x in weak),
         extra_flips=sum(old[x]<=0<dot(result['weights'],x)for x in weak if x not in POS))
    return report

def greedy(case):
    w,v,c,T,P,b,bi=case
    req=resolve(w,T,P,b,bi)
    def deficits(m):
        z=choose(w,v,m)
        gap={x:mu-s*dot(z,x,b,bi)for x,(s,mu)in req.items()}
        if any(gap[x]>0 for x in P):return None
        return sum(max(0,gap[x])for x in T)
    path=[0]
    while True:
        i=path[-1];d=deficits(i)
        if not d:break
        choices=[]
        for j,k in enumerate(c):
            if i>>j&1:continue
            y=i|1<<j
            z=deficits(y)
            if z is not None and z<d:choices.append((-Fraction(d-z,k),j,y))
        if not choices:break
        path.append(min(choices)[2])
    return dict(path=path,deficit=deficits(path[-1]),cost=fee(path[-1],c))
def challenge(e):
    data={}
    for name,t,p in [('atomic',1,4064),('tied',5,1435)]:
        case=((1,)*12,(-1,)*12,PRICE,{0:(1,1),t:(1,1)},{63:1,p:3},1,True)
        best,proof=solve(e,case,full=True)
        greedy_report=greedy(case)
        unguarded=solve(e,(*case[:4],{},1,True))[0]
        assert any(dot(unguarded['weights'],x,1,True)<u for x,u in case[4].items())
        data[name]=dict(exact=best,greedy=greedy_report,unprotected=unguarded)
    assert data['atomic']['exact']['optimal']==(462,) and data['atomic']['greedy']['path']==[0]
    assert data['tied']['exact']['optimal']==(718,739) and data['tied']['greedy']['cost']==36
    w=tuple((i+1)*(-2 if i%2 else 2)for i in range(12))
    v=tuple(-k for k in w)
    chosen=choose(w,v,0xA6D)
    p,t={},{}
    for x in A:
        z=dot(w,x,1,True);y=dot(chosen,x,1,True)
        if z*y>0:p[x]=1+x%min(abs(y),abs(z))
        else:t[x]=(1 if y>0 else -1,1+x%abs(y))
    data['dense']=solve(e,(w,v,PRICE,t,p,1,True),full=True)[0]
    data['dense']['repairs']=len(t)
    data['dense']['protected']=len(p)
    assert data['dense']['optimal']==(0xA6D,)
    one=(2,)*12
    data['incompatible']=solve(e,(one,tuple(-x for x in one),PRICE,{0:(1,1)},{4095:1},-1,True),full=True)[0]
    assert not data['incompatible']['accepted']
    return data

def boundary(e):
    rng=random.Random(186031)
    count=0
    for i in range(32):
        vec=lambda:tuple(rng.randint(-32767,32767)for _ in range(12))
        w,v=vec(),vec()
        c=tuple(rng.randint(1,65535)for _ in range(12))
        bias=rng.randint(-32767,32767)
        bipolar=bool(i%2)
        t,p={},{}
        for j,x in enumerate(rng.sample(A,2+i%7)):
            prev=dot(w,x,bias,bipolar)
            if j%3 and prev:p[x]=rng.randint(1,abs(prev))
            else:t[x]=(rng.choice((-1,1)),rng.randint(1,70000))
        solve(e,(w,v,c,t,p,bias,bipolar))
        count+=1
    w=(32767,)*12
    v=(-32767,)*12
    cost=(65535,)*12
    for flag in (False,True):
        k=solve(e,(w,v,cost,{0:(1,1048575),4095:(-1,1048575)},{},32767,flag),full=True)[0]
        assert not k['accepted']
    seed=form(*maincase()[:5])
    dst=(U*WORDS)()
    raw=e.lib.edit12
    for index,value in [(0,0),(1,65536),(2,0),(3,0),(3,65536),(37,2),(38,1<<20),
                        (38,4<<20),(38,1),(38+4095,2**64-1)]:
        invalid=(U*len(seed))(*seed)
        invalid[index]=value
        assert raw(invalid,C.sizeof(invalid),dst,C.sizeof(dst))==1
    assert raw(seed,C.sizeof(seed)-8,dst,C.sizeof(dst))==1
    assert raw(seed,C.sizeof(seed),dst,C.sizeof(dst)-8)==1
    tied=form((0,)*12,(1,)*12,PRICE,{},{0:1})
    assert raw(tied,C.sizeof(tied),dst,C.sizeof(dst))==1
    return dict(random_exact_families=count,extreme=2,invalid=13)

def timed(e):
    src=form(*maincase()[:5])
    dst=(U*WORDS)()
    f=e.lib.edit12
    n,m=C.sizeof(src),C.sizeof(dst)
    for _ in range(3):assert f(src,n,dst,m)==0
    total=[]
    for _ in range(11):
        t=time.thread_time_ns();wall=time.perf_counter_ns()
        for _ in range(16):assert f(src,n,dst,m)==0
        total.append(((time.thread_time_ns()-t)//16,(time.perf_counter_ns()-wall)//16))
    return dict(native_cpu_median_ns=statistics.median(a for a,b in total),
        native_wall_median_ns=statistics.median(b for a,b in total),groups=11,runs_each=16,
        input_bytes=n,output_bytes=m,stages=12,pairs_per_stage=2048)
def run(editor_path,dual_path):
    if not __debug__:raise RuntimeError('no -O')
    e=Editor(editor_path)
    d=Dual(dual_path)
    out=dict(count=N,cycle_length=len(TOKENS),examples=challenge(e),main=joint(e,d),checks=boundary(e),
        timing=timed(e),files={name:digest((HERE/name).read_bytes())for name in (
           'temporal_editor.py','temporal_check.py','temporal_edit.hepta','temporal_dual.hepta')})
    return out
if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(',',':')))
