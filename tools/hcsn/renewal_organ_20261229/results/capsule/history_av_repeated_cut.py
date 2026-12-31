"""Memory lower bounds for the transducer, independent of acoustic observations."""
from pathlib import Path
import math, os, sys, argparse, itertools, functools, hashlib, json, runpy
os.environ.update(CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
import numpy as np

P=Path(__file__).resolve().parent
TOP=1<<38
M=TOP-4096

def check(x):
    if not x:raise ValueError("separation failure")

def pulses(x):
    f=sum(np.sign(x[3:]-x[3-j:len(x)-j]) for j in (1,2,3))
    return f[:,::2]-f[:,1::2]

def quarter(y,c):
    x=y[:3]
    a,b=c.T
    d,e=x.T
    return 6*(2*int(a@b)-int(a@e)-int(d@b)+int(d@e))-int(d.sum()*e.sum())

def full(x):
    p=pulses(x)
    q=(p[3:]-p[:-3]).reshape(3,6,2)
    return sum(4*(6*int(u@v)-int(u.sum()*v.sum())) for u,v in q.transpose(0,2,1))

def probe(j,h,v):
    c=np.zeros((3,2),np.int64)
    c[h,j]=v
    return c

PROBES=[probe(j,h,v) for j in range(2) for h in range(3) for v in (-6,6)]


A=TOP+1
C=math.comb(A,3)
PERMS=list(itertools.permutations(range(3)))
DUP=[(j,a,b) for j in range(4) for a,b in itertools.combinations(range(3),2)]

def pulse_set_table():
    # First three inputs can be classified by weak order relative to
    # the sorted last three values, since old inputs are never compared with one another.
    options={}
    for order in PERMS:
        before={}
        for old in itertools.product(range(7),repeat=3):
            seq=old+tuple(2*k+1 for k in order)
            s=tuple(sum(int(x<seq[t])-int(x>seq[t]) for x in seq[t-3:t]) for t in range(3,6))
            before[s]=old
        options[order]=before
    choices={}
    for o,p in itertools.product(PERMS,repeat=2):
        for a,v in options[o].items():
            for b,w in options[p].items():
                q=tuple(x-y for x,y in zip(a,b))
                choices[(o,p,q)]=(v,w)
    return choices

TABLE=pulse_set_table()
ORDER=sorted(TABLE)
INDEX={k:i for i,k in enumerate(ORDER)}
K=len(ORDER)
SIDE=K*C*C
LIMIT=SIDE**2+len(DUP)*A**11*13**6

def sorted_rank(x):
    return sum(math.comb(v,i+1) for i,v in enumerate(sorted(x)))

def unrank(n):
    check(0<=n<C)
    x=[]
    for k in (3,2,1):
        lo,hi=k-1,A
        while hi-lo>1:
            mid=(lo+hi)//2
            if math.comb(mid,k)<=n:lo=mid
            else:hi=mid
        x.append(lo)
        n-=math.comb(lo,k)
    check(n==0)
    return x[::-1]

def pack(x,y):
    # x holds the last three four-channel rows, y the last three two-channel pulse differences.
    check(x.shape==(3,4) and y.shape==(3,2) and x.dtype==y.dtype==np.int64)
    check(np.all((x>=0)&(x<=TOP)) and np.all(np.abs(y)<=6))
    for pos,(j,a,b) in enumerate(DUP):
        if x[a,j]==x[b,j]:
            v=pos
            for i,z in enumerate(x.flat):
                if i!=4*b+j:v=v*A+int(z)
            for z in y.flat:v=13*v+int(z)+6
            return SIDE**2+v
    code=0
    for h in range(2):
        r,s=x[:,2*h:2*h+2].T.tolist()
        o,p=[tuple(sorted(q).index(v) for v in q) for q in (r,s)]
        idx=INDEX[(o,p,tuple(y[:,h]))]
        code=code*SIDE+(sorted_rank(r)*C+sorted_rank(s))*K+idx
    return code

def unpack(code):
    check(type(code)==int and 0<=code<LIMIT)
    x=np.zeros((3,4),np.int64)
    y=np.zeros((3,2),np.int64)
    if code>=SIDE**2:
        z=code-SIDE**2
        for i in reversed(range(6)):
            z,r=divmod(z,13)
            y.flat[i]=r-6
        j,a,b=DUP[z//A**11]
        for i in reversed(range(12)):
            if i!=4*b+j:z,x.flat[i]=divmod(z,A)
        x[b,j]=x[a,j]
    else:
        z=code
        for h in (1,0):
            z,v=divmod(z,SIDE)
            ranks,i=divmod(v,K)
            o,p,d=ORDER[i]
            y[:,h]=d
            for j,(rank,order) in enumerate(zip(divmod(ranks,C),(o,p))):
                vals=unrank(rank)
                x[:,2*h+j]=[vals[t] for t in order]
    check(pack(x,y)==code)
    return x,y

def restore(env,h,code):
    x,y=unpack(code)
    q=env["Increment"](h)
    q.samples=list(x)
    # Centering of the two pulses is immaterial. Preserve the difference and legal bounds.
    for u,v in y:
        s,t=np.clip([u,v],-3,3)
        q.pulses.append(np.array([s,s-u,t,t-v],np.int64))
    return q

@functools.lru_cache(None)
def shifts():
    z={0:[]}
    for i in range(6):
        g=range(-6,7,1 if i%3==2 else 2)
        z={key+a*b:path+[(a,b)] for key,path in z.items() for a in g for b in g}
    return z

def offset(a,b):
    check(abs(a-b)>=36 and max(abs(a),abs(b))<=1728)
    k=-(min(a,b)//12+1)
    check(-145<=k<=145 and (a+12*k)*(b+12*k)<0)
    return k
def insert(seq,desired):
    row=[]
    for j,n in enumerate(desired):
        s,t=next((s,t) for s in range(-3,4) for t in range(-3,4) if s-t==n)
        for k,target in enumerate((s,t)):
            u,v,w=sorted(q[2*j+k] for q in seq[-3:])
            row.append({-3:u-8,-2:u,-1:(u+v)//2,0:v,1:(v+w)//2,2:w,3:w+8}[target])
    seq.append(row)

def tail(k):
    seq=[[TOP-1200+128*j]*4 for j in range(3)]
    moves=shifts()[k]
    for i in (0,3):
        for action in moves[i:i+3]:insert(seq,action)
        seq.extend([[TOP-(720 if i==0 else 240)+80*j]*4 for j in range(3)])
    s=np.array(seq,np.int64)
    check(np.all((s>=0)&(s<=TOP)))
    check(np.array_equal(pulses(s),moves[:3]+[(0,0)]*3+moves[3:]+[(0,0)]*3))
    return s

def distinguish(f,g):
    for x in (f,g):
        check(x.shape==(6,4) and np.all((x[:3]>=0)&(x[:3]<=TOP)) and np.all((x[3:]>=1)&(x[3:]<=M)))
        check(all(len(set(z))==3 for z in x[3:].T))
    first=np.array([[TOP-2000+30*t]*4 for t in range(3)],np.int64)
    y,z=pulses(f),pulses(g)
    candidates=[]
    if not np.array_equal(y,z):
        for c in PROBES:
            i,j=next(zip(*np.nonzero(c)))
            row=first.copy()
            row[i,2*j+(1 if c[i,j]>0 else 0)]=0
            candidates.append(row)
        case="delayed"
    else:
        # Some sorted suffix of the last three samples must differ.
        j=next(i for i in range(4) if not np.array_equal(f[:,i],g[:,i]))
        u,v=f[3:,j],g[3:,j]
        i=next(h for h in range(3) if sorted(u[h:])!=sorted(v[h:]))
        k,t=next((a,min(x,y)) for a,(x,y) in enumerate(zip(sorted(u[i:]),sorted(v[i:]))) if x!=y)
        for r in range(2):
            row=first.copy()
            row[i,j]=t
            row[i,j^1]=0
            row[i,(2 if j<2 else 0)+r]=0
            candidates.append(row)
        case="rank%d_%d"%(i,k)
    def eval0(x,row):
        return quarter(pulses(x),pulses(np.vstack([x,row]))[-3:])
    a,b,h=max(((eval0(f,r),eval0(g,r),r) for r in candidates),key=lambda q:abs(q[0]-q[1]))
    k=offset(a,b)
    suffix=np.vstack([h,tail(k)])
    for x,base in ((f,a),(g,b)):
        check(full(np.vstack([x,suffix]))==4*(base+12*k))
    return suffix,case


def construct(entries,values):
    p=np.empty((6,4),np.int64)
    for h,i in enumerate(entries):
        key=ORDER[i]
        for j in range(2):
            a,b,c=values[2*h+j]
            check(1<=a and a+2<=b and b+2<=c<=M)
            categories=[0,a,a+1,b,b+1,c,M+1]
            old=TABLE[key][j]
            p[:3,2*h+j]=[categories[k] for k in old]
            p[3:,2*h+j]=[categories[2*t+1] for t in key[j]]
    return p

def check_count():
    # Check every pair order and difference on both channel pairs.
    counts=[]
    for o in PERMS:
        counts.append([sum(k[:2]==(o,p) for k in ORDER) for p in PERMS])
    check(K==10956 and sum(map(sum,counts))==K)
    lower=(K*math.comb(M-2,3)**2)**2
    check(2**472<lower<=LIMIT<=2**473)
    z=set()
    for i in range(K):
        x=construct((i,K-1-i),[(1,3,M),(4,M-4,M),(8,12,16),(10,24,M)]).copy()
        s=pulses(x)
        check(tuple(s[:,0])==ORDER[i][2] and tuple(s[:,1])==ORDER[K-1-i][2])
        w=pack(x[3:],s)
        z.add(w)
        check((w//SIDE)%K==i and w%K==K-1-i)
    check(len(z)==K)
    for k in range(-145,146):tail(k)
    return dict(alphabet=A,order_counts=counts,paired_codes=K,checked_shifts=291,
                prefix_lower=str(lower),state_upper=str(LIMIT),bits=473,
                total_bytes_in_byte_storage=60,orientation_reset=(TOP-1200))

def test(root):
    f=P/"history_av_repeated.py"
    check(hashlib.sha256(f.read_bytes()).hexdigest()=="0352fd2e28c3ff1e21d3350c08e9d0b2e2a0528168d98ee747d9543144009c2d")
    api=runpy.run_path(str(f))
    h,r=api["Hia"](root),api["Hia"](root)
    result=check_count()
    rng=np.random.default_rng(6194813)
    seen={}
    mode={"normal":0,"tie":0}
    def replay(prefix,suffix):
        whole=np.vstack([prefix,suffix])
        item=api["Increment"](h)
        for row in whole:item.push(row)
        check(item.score==full(whole))
        z=pack(prefix[3:],pulses(prefix))
        mode["tie" if z>=SIDE**2 else "normal"]+=1
        blob=z.to_bytes(60,"little")
        check(blob[59]<2)
        edited=restore(api,r,int.from_bytes(blob,"little"))
        for row in suffix:edited.push(row)
        check(edited.score==item.score and edited.prefix==item.prefix)
        return item.score
    def witness(x,y):
        suffix,reason=distinguish(x,y)
        a,b=replay(x,suffix),replay(y,suffix)
        check(a*b<0)
        seen[reason]=seen.get(reason,0)+1
    for j,i in itertools.product(range(4),range(3)):
        for k in range(3-i):
            a=np.zeros((6,4),np.int64)
            a[3:]=np.arange(1,4)[:,None]*100
            b=a.copy()
            if i==0:
                b[3+k,j]+=1
            else:
                seq=[100,300,500]
                first=seq.pop(k)
                second=seq.pop(k)
                block=np.array(seq[:i-1]+[first,second]+seq[i-1:])[:,None]
                a[3:,j&~1:(j&~1)+2]=block
                b[3:,j&~1:(j&~1)+2]=block
                b[2+i:4+i,j&~1:(j&~1)+2]=a[2+i:4+i,j&~1:(j&~1)+2][::-1]
            witness(a,b)
    for i in range(96):
        entries=rng.integers(0,K,size=(2,2)).tolist()
        values=np.sort(rng.integers(1,M+1,size=(2,4,3)),axis=-1).tolist()
        if i%3==0:values[1]=values[0]
        if i%3==1:entries[1]=entries[0]
        x,y=(construct(e,v) for e,v in zip(entries,values))
        witness(x,y)
    for m in (1,2,3,4,5,100,TOP+1):
        for i in range(16):
            q=rng.integers(0,m,size=(24,4),dtype=np.int64)
            if i%2:q[5,0]=q[3,0]
            replay(q[:6],q[6:])
    result.update(separations=seen,full_hia=h.receipt(),restored_hia=r.receipt(),
                  all_witnesses_strict=True,all_roundtrips_exact=True,paths=mode)
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("deps",type=Path)
    p.add_argument("out",type=Path)
    q=p.parse_args()
    b=(json.dumps(test(q.deps),sort_keys=True,indent=1)+"\n").encode()
    q.out.open("xb").write(b)
    print(q.out.name,hashlib.sha256(b).hexdigest())
