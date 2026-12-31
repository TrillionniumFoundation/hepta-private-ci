"""Fixed-point transfer of a 1..21 step ternary HCSN readout. All integers in the recurrence."""
from pathlib import Path
from fractions import Fraction as F
import sys,os,struct,runpy,tempfile,hashlib,json

HERE=Path(__file__).resolve().parent
def need(ok):
    if not ok:raise ValueError("integer clock")
def sha(b):return hashlib.sha256(b).hexdigest()
def locked(name,h):
    p=HERE/name
    need(p.is_file() and not p.is_symlink() and sha(p.read_bytes())==h)
    return p

second=runpy.run_path(str(locked("history_av_clock_second.py","4cb80c36f10d559e0618c77079df8268f64b594df332b21079e4c81162fa1cef")))
event=second["event"]
clock=event["model"]
sweep=json.loads(locked("history_av_clock_second.json",
        "44f2124fc3b27bf2549b527e5defbf54ecdaf3c20e5704b31a1c8e01673320e1").read_bytes())["sweep"]

def words(work):
    raw=(work/"edge.bin").read_bytes()
    need(sha(raw)==sweep["edge_file"])
    seen=set()
    for packed, in struct.iter_unpack("<Q",raw):
        n=packed>>48
        row=packed&((1<<48)-1)
        need(1<=n<=21 and not row>>(2*n) and packed not in seen)
        seen.add(packed)
        w=[(0,-1,1)[(row>>(2*j))&3] for j in range(n)]
        need(next(u for u in w if u)==-1)
        yield w
    need(len(seen)==7395)

def coefficients(p):
    return [[[[round(F(float(v))*(1<<p)) for v in row] for row in pair] for pair in x] for x in clock.TABLE]

def blob(p):
    b=coefficients(p)
    # Store only the signed representative of a mirrored lane. Omit unused fast boundary.
    values=[b[j][k][c][0] for j in range(3) for k in range(2) for c in range(3 if k==0 else 0,5)]
    need(len(values)==21 and all(0<=v<1<<p for v in values))
    return sum(z<<(i*p) for i,z in enumerate(values)).to_bytes((21*p+7)//8,"little")

def unblob(raw,p):
    need(len(raw)==(21*p+7)//8)
    n=int.from_bytes(raw,"little")
    b=[[] for _ in range(3)]
    for j in range(3):
        b[j]=tuple((n>>(u*p))&((1<<p)-1) for u in range(7))
        n>>=7*p
    need(not n)
    return b

def nearest(n,p):
    if p<0:return n<<(-p)
    if p==0:return n
    q,r=divmod(n,1<<p)
    return q+int(r>(1<<(p-1)) or (r==(1<<(p-1)) and q%2))

def integer_run(x,p,b):
    m=1<<(p-1)
    a,b0,c,d,e,f=[m]*6
    for v in x:
        fast,slow=b[1+v]
        a=nearest(fast[3][0]*a+(fast[4][0]<<p),p)
        b0=nearest(fast[3][1]*b0+(fast[4][1]<<p),p)
        e=nearest(slow[0][0]*e+slow[1][0]*c+(slow[2][0]<<p),p)
        f=nearest(slow[0][1]*f+slow[1][1]*d+(slow[2][1]<<p),p)
        c=nearest(slow[3][0]*c+(slow[4][0]<<p),p)
        d=nearest(slow[3][1]*d+(slow[4][1]<<p),p)
        yield (a,b0,c,d,e,f)

def head(state,p):
    a,b,c,d,e,f=state
    n=8*(b-a)+6*(d-c)+3*(f-e)
    return min(16384,max(-16384,nearest(n,p-11)))

def fixed(x,p,b):
    for state in integer_run(x,p,b):pass
    return head(state,p)

def bound(p):
    need(42<=p<=58)
    z=coefficients(p)
    for i in range(3):
        for k in range(2):
            for j in (0,1):
                db,g,rb,da,ra=[row[j] for row in z[i][k]]
                need(min(db,g,rb,da,ra)>=0 and max(db+g+rb,da+ra)<1<<p)
                need([db,g,rb,da,ra]==[v[1-j] for v in z[2-i][k]])
    a=max(F(float(x)) for x in clock.TABLE[:,:,3,:].flat)
    b=max(F(float(x)) for x in clock.TABLE[:,:,0,:].flat)
    g=max(F(float(x)) for x in clock.TABLE[:,:,1,:].flat)
    eps=F(1,1<<p)
    x=y=F(0)
    for i in range(21):
        x,y=a*x+F(3,2)*eps,b*y+g*x+2*eps
        e=14*x+3*y
        need((e+F(1501,10**16))*4096<F(1,2**21))
    need(2*p<128 and 17*(1<<p)<1<<63)
    return e

def select(work,lib):
    n=event["Native"](lib)
    edge=[]
    for word in words(work):
        a=list(n.sequence(word))[-1][3]
        b=list(n.sequence([-u for u in word]))[-1][3]
        need(a==-b)
        edge.append((word,second["quant"](F(a))))
    stats={}
    best=None
    for p in range(1,59):
        b=coefficients(p)
        witness=None
        errors=0
        for i,(word,y) in enumerate(edge):
            q=fixed(word,p,b)
            if q!=y:
                errors+=1
                if witness is None:witness=dict(input=word,fixed=q,original=y)
                if p<42:break
        if p>=42:
            e=bound(p)
            if errors==0 and best is None:best=p
            stats[p]=dict(checked=i+1,total_wrong_up_to_sign=errors,max_score_error=float(e),first=witness)
            print("p",p,errors,flush=True)
        else:
            need(errors==1 and witness is not None)
            stats[p]=dict(checked=i+1,first=witness)
    need(best is not None)
    return dict(chosen=best,grid=stats,fringe=sweep["edge_file"],ticks=n.receipt(),
                source=sha(Path(__file__).read_bytes()),weights_hex=blob(best).hex(),
                weights_sha256=sha(blob(best)),weights_bytes=len(blob(best)),error_at_42=str(bound(42)),
                scope="Minimum fractional bits in this uniform nearest-even recurrence, fixed initialization and Q12 output.")
if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        need(second["enumerate_words"](root)==sweep)
        clock.emit(Path(sys.argv[2]),select(root,Path(sys.argv[1])))
