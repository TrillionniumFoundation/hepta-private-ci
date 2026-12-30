"""Generate and verify a paired finite-instruction issue / settlement readout."""
import ctypes,hashlib,json,struct,sys,tempfile
from pathlib import Path

Q=1<<24
R=1<<32
B=R//8
def check(ok,label="guard"):
    if not ok:raise ValueError(label)
def sha(x):
    return hashlib.sha256(x).hexdigest()

def score(p,s):
    return R-((4-s)*p*p+s*(Q-p)**2+(1<<17))//(1<<18)
def assess(data):
    reject=(0,0,0,0,1)
    mode,want,b,ack,old,*v=data
    if mode>1 or want>5 or b>B or ack>R or old>Q or max(v)>Q:return reject
    p=v[0]
    def allowed(q):
        return (p==q or q!=Q//2) and all(score(p,s)-score(q,s)<=b for s in range(5))
    i=min((i for i,q in enumerate(v)if allowed(q)),key=lambda j:(abs(v[j]-v[want]),j))
    q=v[i]
    if mode==0:
        return (q,i,b,5,0) if ack==old==0 else reject
    matches=[s for s in range(5)if score(q,s)==ack]
    if q!=old or not matches:return reject
    if len(matches)!=1:
        check(q==p==Q//2)
        return (q,i,b,5,0)
    s=matches[0]
    return (q,i,min(B,b+ack-score(p,s)),s,0)

def source():
    r=["hia-asm.v1 hepta.hia.program.v9 hcsn_four_outcomes",
       "fn four_guard(data:readbuf,out:mutbuf) -> (u32) effects(read,write,trap) entry(init)",
       "block init(data:readbuf,out:mutbuf)"]
    cache={}
    def emit(op,*a,typ="u64",extra=""):
        x="g"+str(len(r))
        r.append("  "+x+":"+typ+" = "+op+"("+",".join(a)+")"+extra)
        return x
    def N(n,t="u64"):
        if (n,t)not in cache:cache[n,t]=emit("const",typ=t,extra=' {"value":'+str(n)+'}')
        return cache[n,t]
    add=lambda x,y:emit("int.add.checked",x,y)
    sub=lambda x,y:emit("int.sub.checked",x,y)
    mul=lambda x,y:emit("int.mul.checked",x,y)
    div=lambda x,y:emit("int.div.checked",x,y)
    ge=lambda x,y:emit("compare.ge",x,y,typ="bool")
    lt=lambda x,y:emit("compare.lt",x,y,typ="bool")
    eq=lambda x,y:emit("compare.eq",x,y,typ="bool")
    both=lambda x,y:emit("bool.and",x,y,typ="bool")
    sel=lambda x,y,z:emit("select",x,y,z)
    Z,O=N(0),N(1)
    choice=lambda x,y,z:eq(sel(x,sel(y,O,Z),sel(z,O,Z)),O)
    valid=eq(Z,Z)
    def step(x):
        nonlocal valid
        valid=both(valid,x)
    def read(j,limit):
        t=emit("buffer.load.u64.le","data",N(8*j,"usize"))
        ok=ge(N(limit),t)
        step(ok)
        return sel(ok,t,Z)
    m,w,b,a,old,*v=[read(j,n) for j,n in enumerate([1,5,B,R,Q]+6*[Q])]
    settle=eq(m,O)
    step(choice(settle,eq(O,O),both(eq(a,Z),eq(old,Z))))
    p=v[0]
    target=p
    for i in range(1,6):target=sel(eq(w,N(i)),v[i],target)
    def loss(x):
        return div(add(mul(x,x),N(32768)),N(65536))
    def ends(q):
        return (loss(q),loss(sub(N(Q),q)))
    def dist(x):
        return sub(sel(ge(x,target),x,target),sel(ge(x,target),target,x))
    q,j=p,Z
    x,y=ends(p)
    s0,s4=x,y
    best=dist(p)
    for i,t in enumerate(v[1:],1):
        left,right=ends(t)
        ok=both(ge(add(x,b),left),ge(add(y,b),right))
        ok=both(ok,choice(eq(t,N(Q//2)),eq(p,t),eq(O,O)))
        d=dist(t)
        take=both(ok,lt(d,best))
        best,q,j=sel(take,d,best),sel(take,t,q),sel(take,N(i),j)
        s0,s4=sel(take,left,s0),sel(take,right,s4)
    def points(u,v,k):
        return sub(N(R),div(add(mul(N(4-k),u),mul(N(k),v)),N(4)))
    count,origin=Z,Z
    for k in range(5):
        match=eq(a,points(s0,s4,k))
        count=sel(match,N(k+1),count)
        origin=sel(match,points(x,y,k),origin)
    step(choice(settle,both(ge(count,O),eq(old,q)),eq(Z,Z)))
    index=sub(sel(ge(count,O),count,O),O)
    index=sel(both(settle,eq(sel(eq(q,N(Q//2)),O,Z),Z)),index,N(5))
    plus=add(b,a)
    left=sub(plus,sel(ge(plus,origin),origin,Z))
    after=sel(settle,sel(ge(N(B),left),left,N(B)),b)
    for i,t in enumerate([q,j,after,index,Z]):
        value=sel(valid,t,O if i==4 else Z)
        r.append("  _ = buffer.store.u64.le(out,"+N(8*i,"usize")+","+value+")")
    code=N(0,"u32")
    return "\n".join(r+["  ret("+code+")","end",""])

PIN={"source":"4e66721d15d309b1b3ad4eaed940687a0974129e21ecd938deef50c446cf7dca","core":"2a34570b4212982eb9066e6fd52ed7f2cce63abd3bb9b57955776044c48384e6","object":"d5a797798e75cf7633a8d4bc0251199f14372378e472f952ce934472c30a11b2","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"6f3799b1fd26448f6e03c94e4b84891f72525b524b9afd64a31811ffd3470f2b","bytes":26008}
def build(root,tmp):
    p=Path(__file__).with_name("four_guard.hepta")
    check(source().encode("ascii")==p.read_bytes(),"source")
    sys.path.insert(0,str(root.resolve()))
    from hepta import hia_agent_assembly as assembler, hia_program_native as compiler
    a=assembler.assemble_program(source())
    m=compiler.emit_program_machine(a,foreign_buffer_exports=(("four_guard",1<<20),))
    check(m.implementation_sha256=="9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","compiler")
    out=tmp/"once.so"
    for path in (out,tmp/"twice.so"):
        compiler.compile_program_machine(m,program=a,output=path,linker="ld")
    check(out.read_bytes()==(tmp/"twice.so").read_bytes(),"repeat")
    got=dict(source=sha(p.read_bytes()),core=a.sha256,object=m.sha256,compiler=m.implementation_sha256,
             elf=sha(out.read_bytes()),bytes=out.stat().st_size)
    check(got==PIN,"identity")
    return out

class Verifier:
    def __init__(self,path=None):
        self.calls=self.rejected=0
        self.trace=hashlib.sha256()
        self.raw=None
        if path is not None:
            self.raw=ctypes.CDLL(str(path.resolve())).four_guard
            self.raw.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
            self.raw.restype=ctypes.c_uint64
    def __call__(self,items):
        raw=struct.pack("<11Q",*items)
        result=assess(items)
        if self.raw is not None:
            inp=ctypes.create_string_buffer(raw)
            out=ctypes.create_string_buffer(b"\xff"*40,40)
            check(self.raw(inp,88,out,40)==0 and inp.raw[:-1]==raw,"native")
            check(struct.unpack("<5Q",out.raw)==result,"mismatch")
        self.calls+=1
        self.rejected+=result[-1]
        self.trace.update(raw+struct.pack("<5Q",*result))
        return result
    def totals(self):
        return dict(calls=self.calls,rejected=self.rejected,sha256=self.trace.hexdigest())
    def controls(self):
        edges=[0,1,Q//2-1,Q//2,Q//2+1,Q-1,Q]
        for p in edges:
            for q in edges:
                need=max(score(p,s)-score(q,s) for s in (0,4))
                for b in sorted({0,1,B,*[u for u in (need-1,need,need+1)if 0<=u<=B]}):
                    v=[p,q,p,q,p,q]
                    issued,i,_,_,rc=self([0,1,b,0,0,*v])
                    check(rc==0 and (issued==q)==(need<=b and (q!=Q//2 or p==q)))
                    for s in range(5):
                        a=score(issued,s)
                        _,_,left,recovered,rc=self([1,1,b,a,issued,*v])
                        check(not rc and (recovered==s if issued!=Q//2 else recovered==5))
                        check(left==min(B,b+a-score(p,s)))
                        check(self([1,1,b,a^1,issued,*v])[-1]==1)
                        check(self([1,1,b,a,issued^1,*v])[-1]==1)
        for j in range(11):
            row=[0]*11
            row[j]=(1<<64)-1
            check(self(row)[-1]==1)
        for j in (3,4):
            row=[0]*11
            row[j]=1
            check(self(row)[-1]==1)
        return self.totals()

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as t:
        v=Verifier(build(Path(sys.argv[1]),Path(t)))
        print(json.dumps(dict(identity=PIN,controls=v.controls())))
