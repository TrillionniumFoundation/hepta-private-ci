"""23-bit causal cursor, preserving R8 at all three endpoints when the spare field is empty."""
from pathlib import Path
import sys,bisect
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r9_layout as f
from r9_layout import need,sha,c
K=f.K

def starts(k):
    a=[0]
    for j in range(17):a.append(a[-1]+(max(0,j-k)+1)*(1<<min(k,j)))
    return a
A=starts(K)
B=starts(4)
MID=48*49*28*2
LATE=MID+49*4*A[-1]
END=LATE+4*49*17*B[-1]
need(END<=1<<23,'cursor bound')
def compact(t,k,j,q,z):
    need(0<=j<=16 and 0<=z<1<<min(k,j) and 0<=q-z.bit_count()<=max(0,j-k),'observation counts')
    return t[j]+((q-z.bit_count())<<k)+z
def unpack(t,k,index):
    need(0<=index<t[-1],'word')
    j=bisect.bisect_right(t,index)-1
    other,z=divmod(index-t[j],1<<k)
    return j,other+z.bit_count(),z
def short(state):
    i,r=divmod(state-MID,A[-1])
    cc,b=divmod(i,4)
    return cc,b,*unpack(A,K,r)
def long(state):
    i,r=divmod(state-LATE,B[-1])
    group,last=divmod(i,17)
    stage,cc=divmod(group,49)
    j,q,z=unpack(B,4,r)
    need(j>0,'start')
    return stage,cc,last,j,q,z
def validate(v):
    need(type(v)is int and 0<=v<END,'cursor')
def late(stage,cc,last,j,q,z):
    return LATE+((stage*49+cc)*17+last)*B[-1]+compact(B,4,j,q,z)
def feed(state,sign):
    validate(state)
    need(type(sign)is int and sign in (-1,1),'sign')
    bit=int(sign>0)
    if state<MID:
        z,prev=divmod(state,2)
        r,turns=divmod(z,28)
        t,cc=divmod(r,49)
        need(cc<=t and turns<=max(0,t-1),'prefix counts')
        turns=min(27,turns+int(t>0 and prev!=bit))
        cc+=bit
        if t<47:return (((t+1)*49+cc)*28+turns)*2+bit
        b=f.tr.a.d.group(cc,turns)
        return MID+(4*cc+b)*A[-1]
    if state<LATE:
        cc,b,j,q,z=short(state)
        if j<16:
            tail=compact(A,K,j+1,q+bit,(2*z+bit)% (1<<K))
            return MID+(4*cc+b)*A[-1]+tail
        return late(0,cc,q,1,bit,bit)
    stage,cc,last,j,q,z=long(state)
    if j<16:return late(stage,cc,last,j+1,q+bit,(2*z+bit)%16)
    need(stage<3,'end')
    return late(stage+1,cc,q,1,bit,bit)
def addresses(state,prior):
    validate(state)
    need(type(prior)is int and prior in (-1,1)and state>=MID,'prior')
    if state<LATE:
        cc,g,j,q,z=short(state)
        need(j==16,'short endpoint')
        n=64
    else:
        stage,cc,g,j,q,z=long(state)
        need(j==16 and stage in (1,3),'late endpoint')
        n=80+16*stage
    if prior<0:
        cc,q,z=48-cc,16-q,(1<<f.tile(n)[1])-1-z
        if n!=64:g=16-g
    old,neg=f.inherited(n,cc,g,q,z)
    return old,neg,f.BASES[n]+f.index(n,cc,g,q,z)

def spare():
    all_long=set(long_index for long_index in f.long.IDX)
    out=[]
    for i in range(53312):
        q,z=divmod(i%272,16)
        if not 0<=q-z.bit_count()<=12 and i not in all_long:
            out.append(i)
    need(len(out)==11711,'capacity')
    return tuple(out)
FREE=spare()
BITS=20
CAPACITY=(len(FREE)-10)//BITS
def word(w,start,n):
    return sum(((w[i//8]>>(i%8))&1)<<j for j,i in enumerate(FREE[start:start+n]))
def slot(w,j):return word(w,10+BITS*j,BITS)
def blank(w):
    need(type(w)is bytes and len(w)==6664,'raw field')
    a=bytearray(w)
    for i in FREE:a[i//8]&=255^(1<<(i%8))
    return bytes(a)
def write(w,codes):
    need(w==blank(w),'nonempty overlay')
    need(type(codes)is list and len(codes)<=CAPACITY and codes==sorted(set(codes))
         and all(type(i)is int and 0<=i<f.COUNT for i in codes),'extension')
    ids=[len(codes)>>k&1 for k in range(10)]
    for x in codes:ids.extend(x>>j&1 for j in range(BITS))
    return c.apply(w,[i for i,b in zip(FREE,ids)if b])
def decode(w):
    v=blank(w)
    count=word(w,0,10)
    need(count<=CAPACITY,'length')
    codes=[slot(w,i)for i in range(count)]
    need(write(v,codes)==w,'canonical encoding')
    return codes
def act(state,prior,w):
    # Caller checks the whole field identity once on installation.
    old,neg,new=addresses(state,prior)
    b=bool(w[old//8]>>(old%8)&1)^neg
    lo=0;hi=word(w,0,10)
    need(hi<=CAPACITY,'length')
    while lo<hi:
        j=(lo+hi)//2
        k=slot(w,j)
        if k==new:return prior if b else -prior
        if k<new:lo=j+1
        else:hi=j
    return -prior if b else prior
def install(w,picks):
    codes=[]
    for n,A in zip(f.NAMES,picks,strict=True):
        need(type(A)is list and A==sorted(set(A)),'indices')
        for i in A:f.key(n,i)
        codes.extend(f.BASES[n]+i for i in A)
    after=write(w,codes)
    need(decode(after)==codes and blank(after)==w,'storage')
    return after
def query(cell,state,w):
    import r6_runtime as run
    st,cur=state
    need(st.cursor in f.NAMES,'endpoint')
    expected=64 if cur<LATE else 80+16*long(cur)[0]
    need(expected==st.cursor,'crossed cursor')
    _,last,_=cell.step(run.np.zeros(32),st)
    prior=1 if last.boundary[0,0]>last.boundary[0,1]else -1
    return act(cur,prior,w)
def step(cell,state,sign):
    import r6_runtime as run
    st,cur=state
    nxt=feed(cur,sign)
    x=run.np.zeros(32);x[0]=sign
    _,st,_=cell.step(x,st)
    return st,nxt
