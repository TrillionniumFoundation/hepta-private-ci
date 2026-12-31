"""Two-state v9 analytic update with small Q24 times and 24 carried fractional bits."""
import argparse,ctypes,hashlib,json,struct,sys,tempfile
from pathlib import Path
def sha(raw):return hashlib.sha256(raw).hexdigest()
def check(cond):
    if not cond:raise ValueError("verification")
def build(deps,src,work):
    check(sha(src.read_bytes())==SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('risk_clock',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='5fbe8d57ed21e5c2e21cd0b6b09a21f8e65acf5928c6a87b019c917e77693e53'
FROZEN={"core":"03644c48ae53a06cddb4b08a219477a228098a56006280663500a5ad7b04c3cf","object":"852bf43f757fd931d34c7203377772eef9988170afa3d83ada1929ba856db2e2","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"e234aa43214384a7056ed0c89d580e057d078401527c4d22be02d7a9c503b270","bytes":34200,"rebuilt_twice":True}

import random,math
from collections import Counter
from fractions import Fraction as F
SRC_OLD="137b134a064e83e16a0b8ed5fbaa30bdef10ce9915e56fd2a5b4763b71b176e3"
OLD_HIA="ff61e5b74fdaa153cc1b23b4d56145358f650e4a39216c2ef8ecb5e480b45cd5"
D=1<<24
Q=1<<31
START=(Q*D//2,0)
EMPTY=(0,)*7
MARGIN=20*(1<<17)
def rounded(n,d):return (n+d//2)//d

def decay(x):
    if x>=24*Q:return 0
    s=rounded(x,256)
    f=Q
    for j in range(7,0,-1):f=Q-rounded(s*f,Q*j)
    for _ in range(8):f=rounded(f*f,Q)
    return f

def reference(v):
    caps=[Q*D]*2+[Q]*5+[3600*D,2]+[0x7fefffff,2**32-1]*3
    if len(v)!=15 or any(i>j or i<0 for i,j in zip(v,caps)):return None
    a,b,r,e,p,u,g,t,mode,hi,lo,ah,al,bh,bl=v
    w=rounded(33*abs(Q-2*r),20)
    z=decay(w)
    h=rounded((5*Q//8+rounded(w,4))*z,Q) if 2*r<=Q else Q-rounded(3*Q//8*z,Q)
    lam=Q//2+min(Q,h)
    steady=rounded(Q**2//2,lam)
    alpha=decay(rounded(min(t,48*D)*lam,D))
    beta=decay(8*t)
    def advance(u,goal,rate,retain):
        before=rounded(u,D)
        if t>=D//8:return D*rounded(retain*before+(Q-retain)*goal,Q)
        y=rounded(rate*t,D)
        factor=Q
        for k in range(9,1,-1):
            factor=Q-rounded(y*factor,k*Q)
        speed=rounded(rate*factor,Q)
        flux=rounded(abs(goal-before)*speed,Q)
        advanced=u+(-t if before>goal else t)*flux
        check(0<=advanced<=Q*D)
        check(min(u,goal*D)<=advanced<=max(u,goal*D))
        return advanced
    raw_a=advance(a,steady,lam,alpha)
    raw_b=advance(b,r,Q//16,beta)
    a=rounded(raw_a,D)
    b=rounded(raw_b,D)
    stale=int(mode>=1 and (hi,lo)>(1<<30,0))
    missing=int(mode==2 and (bh,bl)>(ah,al))
    logits=(28*Q-10*r+4*e+2*g+20*a-6*b,(40+80*missing)*Q,(30+40*stale)*Q-4*e+40*u,21*Q+20*p)
    high,second=sorted(logits,reverse=True)[:2]
    gap=high-second
    decision=1 if g==0 else 4 if gap<=MARGIN else logits.index(high)
    return raw_a,raw_b,*logits,decision,gap

def native(dll):
    fun=ctypes.CDLL(str(dll.resolve())).risk_clock
    fun.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
    fun.restype=ctypes.c_uint64
    counts=Counter()
    def issue(v,n=120,m=64):
        raw=struct.pack('<15Q',*v)+bytes(8)
        src=ctypes.create_string_buffer(raw,len(raw))
        init=b'\x7e'*72
        dst=ctypes.create_string_buffer(init,len(init))
        expected=reference(v)if(n,m)==(120,64)else None
        rc=fun(src,n,dst,m)
        check(src.raw==raw and init[-8:]==dst.raw[-8:]and rc==int(expected is None))
        if rc:
            check(dst.raw==init)
            counts['invalid']+=1
            return None
        result=struct.unpack('<8Q',dst.raw[:64])
        check(result==expected)
        counts['defer' if result[6]==4 else 'issued']+=1
        return result
    return issue,counts

def hit(x):
    w=1.65*abs(1-2*x)
    return (.625+.25*w)*math.exp(-w)if x<=.5 else 1-.375*math.exp(-w)


def exact(state,signal):
    a,b=state
    r,e,p,u,g,d=signal
    lam=.5+hit(r)
    a+=(.5/lam-a)*-math.expm1(-lam*d)
    b+=(r-b)*-math.expm1(-d/16)
    real=(-.6-.5*r+.2*e+.1*g+a-.3*b,0.,-.5-.2*e+2*u,-.95+p)
    return (a,b),real

def one(fn,fixed,real,words):
    q=fn([*fixed,*words,*EMPTY])
    real,score=exact(real,tuple(t/(D if i==5 else Q)for i,t in enumerate(words)))
    verify=1 if words[4]==0 else score.index(max(score))
    check(q[6] in (4,verify))
    discrepancy=(abs(q[0]/(Q*D)-real[0]),abs(q[1]/(Q*D)-real[1]),
                 max(abs(x/(20*Q)-2-y)for x,y in zip(q[2:6],score)))
    check(discrepancy[0]<=31000/Q and discrepancy[1]<=60000/Q and discrepancy[2]<=50000/Q)
    return q[:2],real,discrepancy,q

def tiny(fn):
    # Nearest rounding of the exact single step on a Q31 lattice always
    # drops the entire memory increment here. No old short-time kernel assumed.
    dt=1/D
    r=1/16
    exact_one=r*(-math.expm1(-dt/16))
    check(exact_one*Q<.5 and round(exact_one*Q)==0)
    words=(Q//16,0,0,0,Q,1)
    state=START
    n=1<<16
    for _ in range(n):
        w=fn([*state,*words,*EMPTY])
        check(w[1]>state[1])
        state=w[:2]
    expected=r*(-math.expm1(-n*dt/16))
    # A single equivalent constant exposure must agree to the uniform error, too.
    single=fn([*START,*words[:5],n,*EMPTY])
    read=state[1]/(Q*D)
    collapsed=single[1]/(Q*D)
    check(abs(expected-read)<1e-11 and abs(expected-collapsed)<1e-11)
    return dict(ticks=n,dt_q24=1,risk='1/16',rounded_q31=0,expected=expected,
                carried=read,native_single_exposure=collapsed,absolute_error=abs(expected-read),
                first_ideal_increment_q31=Q*exact_one)

def controls(fn):
    x=[*START,0,0,0,0,Q,D,*EMPTY]
    for n,m in ((112,64),(128,64),(120,56),(120,72)):fn(x,n,m)
    caps=[Q*D]*2+[Q]*5+[3600*D,2]+[0x7fefffff,2**32-1]*3
    for i,cap in enumerate(caps):
        for t in (0,cap,cap+1,2**64-1):
            v=x.copy()
            v[i]=t
            fn(v)
    for d in (0,1,D//8-1,D//8,D//8+1,48*D-1,48*D,48*D+1,3600*D):
        for u in (0,D//2-1,D//2,D//2+1,Q*D-D//2,Q*D-1,Q*D):
            for r in (0,Q//2-1,Q//2,Q//2+1,Q):
                v=fn([u,Q*D-u,r,0,0,0,Q,d,*EMPTY])
                if not d:check(v[:2]==(u,Q*D-u))

def stress(fn):
    largest=[0.]*3
    distribution=Counter()
    rng=random.Random(297)
    for t in range(16):
        fixed=START
        real=(.5,0.)
        for i in range(2048):
            if t<4:
                dt=(1,2,D//8-1,D//8)[t]
            else:
                dt=rng.choice([0,1,7,11,D//8-1,D//8,D//8+1,rng.randrange(D//8),rng.randrange(3600*D)])
            distribution['zero'if dt==0 else 'small' if dt<D//8 else 'regular']+=1
            words=tuple(rng.randrange(Q+1)for _ in range(5))+(dt,)
            fixed,real,err,v=one(fn,fixed,real,words)
            largest=[max(a,b)for a,b in zip(err,largest)]
    return dict(steps=sum(distribution.values()),durations=dict(distribution),max_error=largest)

def compare_old(old,dll,cache,fn):
    rows,_,_=old.archives(cache)
    oldfn,count=old.native(dll)
    valid=0
    for p in rows[1:]:
        for item in p['cases']:
            prev=old.START
            now=START
            for x,m in zip(item['events'],item['metadata_words'],strict=True):
                words=[round(x[k]*Q)for k in ('risk','evidence','progress','uncertainty','budget')]
                words+=[round(x['dt']*D),*m]
                a=oldfn([*prev,*words])
                b=fn([*now,*words])
                check((a[0]*D,a[1]*D,*a[2:])==b)
                prev,now=a[:2],b[:2]
                valid+=1
    check(valid==594)
    return dict(rows=valid,old_issued=dict(count),all_four_scores_equal=True,states_equal_after_rescaling=True)

def proof_numbers():
    # Directed upper bounds, all in Q31 units; x in [0,3/16].
    x=F(3,16)
    trunc=Q*x**9/math.factorial(10)
    rounding=F(1,2)/(1-x/2)
    input_error=F(1,4)
    total=trunc+rounding+input_error
    check(total<1)
    # For phi(t)=(1-exp(-t))/t, the exact velocity is rate*phi(rate*d).
    # Its derivative w.r.t. rate equals exp(-rate*d), hence <= 1.
    ready_speed=F(3,2)*total+F(1,2)+432
    memory_speed=F(1,16)*total+F(1,2)
    err_a=ready_speed+F(3,2)*(865+F(1,2))+F(1,2)
    err_b=memory_speed+F(1,16)*(F(1,2)+F(1,2))+F(1,2)
    lower_a=F(1,2)/(1+F(3,16))
    lower_b=F(1,16)/(1+F(1,128))
    check(err_a/lower_a<4200 and err_b/lower_b<20)
    check((F(94,100)*31000+1807)<31000 and (F(993,1000)*60000+417)<60000)
    return dict(phi_rounding_bound=str(total),short_ready_uniform_lt=4200,short_memory_uniform_lt=20,
                all_ready_uniform_lt=31000,all_memory_uniform_lt=60000,
                all_per_score_uniform_lt=50000)

def run():
    args=argparse.ArgumentParser()
    args.add_argument('cache',type=Path)
    args.add_argument('deps',type=Path)
    a=args.parse_args()
    folder=Path(__file__).resolve().parent
    check(sha((folder/'history_risk2.py').read_bytes())==SRC_OLD)
    check(sha((folder/'risk2.hepta').read_bytes())==OLD_HIA)
    sys.path.insert(0,str(folder))
    import history_risk2 as old
    evidence=proof_numbers()
    with tempfile.TemporaryDirectory()as x:
        where=Path(x)
        one_dir=where/'short';one_dir.mkdir()
        two_dir=where/'reference';two_dir.mkdir()
        pin,dll=build(a.deps,folder/'risk_clock.hepta',one_dir)
        frozen,previous=old.build(a.deps,folder/'risk2.hepta',two_dir)
        check(pin==FROZEN and frozen==old.FROZEN)
        fn,count=native(dll)
        controls(fn)
        edge=dict(count)
        count.clear()
        replay=compare_old(old,previous,a.cache,fn)
        count.clear()
        probe=tiny(fn)
        probe['checked']=dict(count)
        count.clear()
        stable=stress(fn)
        stable['checked']=dict(count)
    result=dict(native=pin,source_sha256=SRC,old_reference_sha256=SRC_OLD,
                old_source_sha256=OLD_HIA,controls=edge,replay=replay,tiny=probe,
                stability=stable,proof=evidence,added_objects=0)
    print(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False))

if __name__=='__main__':run()
