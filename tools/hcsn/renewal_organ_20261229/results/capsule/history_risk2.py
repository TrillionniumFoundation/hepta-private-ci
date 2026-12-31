"""Aggregate checks on Git objects only. Never unpack into files or import historical code."""
import argparse,base64,csv,hashlib,io,json,lzma,math,re,struct,tarfile,zipfile,zlib
from pathlib import Path,PurePosixPath
from collections import Counter
def check(ok,message="verification"):
    if not ok:raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
CAP=96<<20
def decode(x):
    if x.startswith(b"\x1f\x8b"):
        d=zlib.decompressobj(31)
        out=d.decompress(x,CAP)
        check(d.eof and not d.unused_data and not d.unconsumed_tail)
        return out
    if x.startswith(b"\xfd7zXZ\0"):
        d=lzma.LZMADecompressor(memlimit=CAP)
        out=d.decompress(x,max_length=CAP)
        check(d.eof and not d.unused_data)
        return out
    raise ValueError("unknown frame")
def members(x):
    consumed=n=0
    seen=set()
    def take(name,size):
        nonlocal consumed,n
        n+=1
        consumed+=size
        check(0<=size<=CAP and consumed<=CAP and n<=12000)
        p=PurePosixPath(name)
        check(not p.is_absolute() and ".."not in p.parts and "\\" not in name and len(name)<4096 and name not in seen)
        seen.add(name)
    if x.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(x))as z:
            for row in z.infolist():
                if row.is_dir():continue
                take(row.filename,row.file_size)
                check(row.compress_type in (0,8) and not row.flag_bits & 1)
                with z.open(row) as f:y=f.read(row.file_size+1)
                check(len(y)==row.file_size and row.CRC==zlib.crc32(y))
                yield row.filename,y
    else:
        with tarfile.open(fileobj=io.BytesIO(x),mode="r:")as t:
            for row in t:
                if row.isdir():continue
                check(row.isfile()and not row.sparse)
                take(row.name,row.size)
                y=t.extractfile(row).read(row.size+1)
                check(len(y)==row.size)
                yield row.name,y
def content(root,ref):
    code,oid,n,digest=ref
    b=(root/oid).read_bytes()
    check(len(b)==n and sha(b)==digest and hashlib.sha1(("blob %d\0"%n).encode()+b).hexdigest()==oid,code)
    return b

REFS=[["B1256","07323b5329ed78713f4d89a5c0c87f2a6f615c84",16735,"577aab108dd087a888bbe894dcd0164f432f69e1b4e3aa40ffbabfee888fd247"],["B13161","4b4fe5fe201b22d9b065b44b8fa0b2b968ed8167",4236,"06fe3ed3605966550399da32941c45e13c4009cca18a0c86490ee60e8ab6330e"],["P10487","5fe98ddfbdc74ac7bb5ac66af1d30782493dbbf7",603880,"061b1ea5a33e148d130ced15deeec73e55587fac354972902f45f295a53a266e"],["P8895","b5068d22cda58289739c4b144449a7316d632603",53950,"2da1182ba5b9f79a8db76a208f857bbc416a5039c5ca91172e2dacccfcf8c5ab"]]
COUNT=2
def canonical(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True,allow_nan=False).encode()
def unique(pairs):
    out={}
    for k,v in pairs:
        check(k not in out,"duplicate")
        out[k]=v
    return out
def parse(s):
    return json.loads(s,object_pairs_hook=unique,parse_constant=lambda v:check(False,"nonfinite"))
def roll(previous,ordered):
    check(ordered==sorted(set(ordered))and len(ordered)==44762)
    def pair(mask):
        old=[x for k,x in enumerate(ordered)if not (mask>>k&1)]
        rem=[x for k,x in enumerate(ordered)if (mask>>k&1)]
        return dict(covered=len(old),remaining=len(rem),covered_ids_sha256=sha(canonical(old)),
                    remaining_ids_sha256=sha(canonical(rem)),remaining_zero_based_ledger_hex=format(mask,"x"))
    bits=int(previous["remaining_zero_based_ledger_hex"],16)
    check(bits.bit_length()<=len(ordered) and previous["covered"]==42144)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))



import os,sys,tempfile,ctypes,random
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from collections import defaultdict
from fractions import Fraction
def build(deps,src,work):
    check(sha(src.read_bytes())==SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('risk2',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='ff61e5b74fdaa153cc1b23b4d56145358f650e4a39216c2ef8ecb5e480b45cd5'
FROZEN={"core":"edac6938a89ab5686791dbaaad196f3ea93d7ff04c088c7e82600d7ac73ebcef","object":"e8a1c8b9aafbdae51056b00079befd04c55fb7f52e3617b1ad0e187eaf86553e","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"7f6702c852579b639717399ba906cd7ea9d879e8175d2db230abd7188fb16a28","bytes":30096,"rebuilt_twice":True}
Q=1<<31
D=1<<24
MARGIN=20*(1<<17)
EMPTY=[0]*7
START=(Q//2,0)
ZERO=[0.,0.,0.,0.,.25,.125]
ACTIONS=("ACT","WAIT","OBSERVE","STOP","DEFER")

def archives(cache):
    references={}
    seen=Counter()
    for r in REFS[COUNT:]:
        raw=content(cache,r)
        for path,blob in members(raw):
            oid=hashlib.sha1(('blob %d\0'%len(blob)).encode()+blob).hexdigest()
            for tag,h,n,d in REFS[:COUNT]:
                if h==oid:
                    check(len(blob)==n and sha(blob)==d)
                    seen[tag]+=1
                    references[tag]=blob
            if r[0]=='P10487':
                name=PurePosixPath(path).name
                if name in ('INPUT.json','DEVICE_RESULT.json'):
                    check(name not in references)
                    references[name]=parse(blob)
    check(seen['B1256']==1 and seen['B13161']==2)
    png=references['B1256']
    check(png.startswith(b'\x89PNG\r\n\x1a\n'))
    i=8
    chunks=0
    while i<len(png):
        n=int.from_bytes(png[i:i+4],'big')
        b=png[i+4:i+8+n]
        check(i+12+n<=len(png)and zlib.crc32(b)==int.from_bytes(png[i+8+n:i+12+n],'big'))
        if i==8:check(n==13 and b[:4]==b'IHDR'and struct.unpack('>2I',b[4:12])==(800,600))
        i+=12+n
        chunks+=1
    check(b==b'IEND')
    shader=references['B13161'].decode('ascii')
    for s in ('ready[4],memory[12],f[28]','f[10u+i]=ready[i]','f[14u+i]=memory[i]',
              'profile>=1u','profile==2u','heads[16u+i]>heads[16u+action]','events[e+4u]<=0.0'):
        check(s in shader)
    return references['INPUT.json']['profiles'],references['DEVICE_RESULT.json']['profiles'],dict(
        matching_members=dict(seen),png_chunks=chunks,shader_bytes=len(shader))

def rounded(n,d):return (n+d//2)//d

def decay(x):
    if x>=24*Q:return 0
    s=rounded(x,256)
    f=Q
    for j in range(7,0,-1):f=Q-rounded(s*f,Q*j)
    for _ in range(8):f=rounded(f*f,Q)
    return f

def reference(v):
    caps=[Q]*7+[3600*D,2]+[0x7fefffff,2**32-1]*3
    if len(v)!=15 or any(i>j or i<0 for i,j in zip(v,caps))or 0<v[7]<D//8:return None
    a,b,r,e,p,u,g,t,mode,hi,lo,ah,al,bh,bl=v
    w=rounded(33*abs(Q-2*r),20)
    z=decay(w)
    h=rounded((5*Q//8+rounded(w,4))*z,Q) if 2*r<=Q else Q-rounded(3*Q//8*z,Q)
    lam=Q//2+min(Q,h)
    steady=rounded(Q**2//2,lam)
    alpha=decay(rounded(min(t,48*D)*lam,D))
    beta=decay(8*t)
    a=rounded(alpha*a+(Q-alpha)*steady,Q)
    b=rounded(beta*b+(Q-beta)*r,Q)
    stale=int(mode>=1 and (hi,lo)>(1<<30,0))
    missing=int(mode==2 and (bh,bl)>(ah,al))
    logits=(28*Q-10*r+4*e+2*g+20*a-6*b,(40+80*missing)*Q,(30+40*stale)*Q-4*e+40*u,21*Q+20*p)
    high,second=sorted(logits,reverse=True)[:2]
    gap=high-second
    decision=1 if g==0 else 4 if gap<=MARGIN else logits.index(high)
    return a,b,*logits,decision,gap

def native(dll):
    fun=ctypes.CDLL(str(dll.resolve())).risk2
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

def step(rolling,signal,meta,fn):
    fixed,real=rolling
    r,e,p,u,g,t=signal
    check(all(0<=v<=1 for v in signal[:5])and(t==0 or .125<=t<=3600)and (not g or g>=1/Q))
    x=[round(v*Q)for v in signal[:5]]+[round(t*D)]
    obs=fn([*fixed,*x,*meta])
    mode,hi,lo,ah,al,bh,bl=meta
    y=mode>=1 and (hi,lo)>(1<<30,0)
    z=mode==2 and (bh,bl)>(ah,al)
    a,b=real
    l=.5+hit(r)
    a+=(.5/l-a)*-math.expm1(-l*t)
    b+=(r-b)*-math.expm1(-t/16)
    scores=(-.6-.5*r+.2*e+.1*g+a-.3*b,4.*z,-.5-.2*e+2*u+2.*y,-.95+p)
    target=1 if g==0 else scores.index(max(scores))
    check(obs[6] in (4,target))
    diff=[abs(obs[0]/Q-a),abs(obs[1]/Q-b),max(abs(i/(20*Q)-2-j)for i,j in zip(obs[2:6],scores))]
    check(diff[0]<=31000/Q and diff[1]<=60000/Q and diff[2]<=50000/Q)
    return (obs[:2],(a,b)),obs,diff

def first():return START,(.5,0.)
def controls(fn):
    x=[*START,0,0,0,0,Q,D,*EMPTY]
    for n,m in ((112,64),(128,64),(120,56),(120,72)):fn(x,n,m)
    caps=[Q]*7+[3600*D,2]+[0x7fefffff,2**32-1]*3
    for i,cap in enumerate(caps):
        for t in [0,cap,cap+1,2**64-1]:
            v=x.copy()
            v[i]=t
            fn(v)
    for dt in (0,1,D//8-1,D//8,D//8+1,48*D-1,48*D,48*D+1,3600*D):
        for r in (0,Q//2-1,Q//2,Q//2+1,Q):
            for kind in (0,1,2):
                for h in (0,1):
                    v=[*START,r,0,0,Q,Q,dt,kind,1<<30,h,0,0,0,h]
                    fn(v)
    # A genuine equality of ACT and WAIT. Zero budget overrides all ties.
    for delta in (0,1,655360,655361):
        ans=fn([*START,0,delta,0,0,Q,0,*EMPTY])
        check(ans[6]==(4 if delta<=655360 else 0))
    check(fn([*START,0,0,Q,Q,0,0,*EMPTY])[6]==1)

def stress(fn):
    rng=random.Random(257)
    largest=np.zeros(3)
    steps=0
    for trial in range(16):
        state=first()
        for i in range(2048):
            if trial==0:
                x=[.5,0.,0.,.25,.25,.125]
            else:
                x=[rng.random()for _ in range(5)]
                x.append(rng.choice([0.,.125,.125+rng.random()*1e-6,.125+rng.random()*10,48.,3600.]))
            state,out,err=step(state,x,EMPTY,fn)
            largest=np.maximum(largest,err)
            steps+=1
    return dict(steps=steps,max_error=largest.tolist())

def weights(p):
    v=np.array(p['weights'])
    exact=np.zeros((4,28))
    exact[0,[0,1,2,5,10,16]]=[-12,-10,4,2,20,-6]
    exact[2,[0,2,4,26]]=[-10,-4,40,40]
    exact[3,[0,3]]=[-19,20]
    exact[1,27]=80
    check(v.shape==(11,4,p['width']))
    err=0.
    for k in (4,8):
        for row,reference in zip(v[k],exact):
            residual=sum(abs(Fraction.from_float(float(vv))-Fraction(int(cc),20))for vv,cc in zip(row,reference))
            check(residual<Fraction(1,10**13))
            err=max(err,float(residual))
    return err
def replay(inputs,devices,fn):
    out=[]
    for p,h in zip(inputs[1:],devices[1:],strict=True):
        err=weights(p)
        width=p['width']
        check(h['width']==width)
        align=Counter()
        maximum=np.zeros(3)
        compared=np.zeros(2)
        minimum=1<<60
        cohorts=defaultdict(Counter)
        previous=defaultdict(Counter)
        ablated=Counter()
        for c,old in zip(p['cases'],h['observations'],strict=True):
            state=first()
            for j,(event,words,prior,gpu)in enumerate(zip(c['events'],c['metadata_words'],c['reference'],old['values'],strict=True)):
                x=[event[k]for k in ('risk','evidence','progress','uncertainty','budget','dt')]
                check(words[0]<=width-26)
                state,res,diff=step(state,x,words,fn)
                minimum=min(minimum,res[7])
                maximum=np.maximum(maximum,diff)
                check(ACTIONS[int(gpu[116])]==prior['action'])
                check(int(gpu[116])==res[6] or res[6]==4)
                reference=np.array(prior['features'])
                check(abs(reference[10]-state[1][0])<1e-12 and abs(reference[16]-state[1][1])<1e-12)
                revised=np.array(res[2:6])/(20*Q)-2
                compared=np.maximum(compared,[np.max(abs(np.asarray(prior['heads'])[k]-revised))for k in (4,8)])
                align['deferred' if res[6]==4 else 'same']+=1
                if j==1:
                    cohorts[tuple(x)+tuple(words)][c['expected']]+=1
                    previous[tuple(x)+tuple(words)+(c['events'][0]['risk'],)][c['expected']]+=1
                    for label,da,dm in (('ready_only',0,res[1]),('slow_only',Q//2-res[0],0),
                                         ('neither',Q//2-res[0],res[1])):
                        logits=list(res[2:6])
                        logits[0]+=20*da+6*dm
                        a=1 if x[4]==0 else logits.index(max(logits))
                        ablated[label]+=int(ACTIONS[a]==c['expected'])
                    align['last']+=1
                    align['last_correct']+=int(ACTIONS[res[6]]==c['expected'])
        out.append(dict(width=width,max_weight_row_l1=err,counts=dict(align),max_state_score_error=maximum.tolist(),
              observed_min_margin=minimum/(20*Q),max_change_decision_proposal=compared.tolist(),
              fixed_ablation_last_correct=ablated,
              plus_previous_risk_ceiling=sum(max(c.values())for c in previous.values()),
              exact_last_input_groups=len(cohorts),last_input_only_ceiling=sum(max(c.values())for c in cohorts.values())))
    return out

def witnesses(fn):
    x=0.
    y=.5
    for _ in range(60):
        c=(x+y)/2
        if hit(c)<.5:x=c
        else:y=c
    root=(x+y)/2
    check(abs(hit(root)-.5)<1e-14)
    slope=1.65*(.75+.5*1.65*(1-2*root))*math.exp(-1.65*(1-2*root))
    alpha,beta=math.exp(-1),math.exp(-1/16)
    derivative=-.5*slope*(1-alpha)
    jacobian=(1-beta)*derivative*(alpha-beta)
    thresholds=[]
    for dt in (.125,.25):
        s=first()
        for t in (root,root):
            s,_,_=step(s,[t,0.,0.,0.,.25,1.],EMPTY,fn)
        s,_,_=step(s,[0.,0.,0.,0.,.25,dt],EMPTY,fn)
        a,b=s[1]
        thresholds.append((.575-a+.3*b)/.2)
    check(all(.0624<q<.4688 for q in thresholds) and jacobian>0)
    # Equal last frames, opposing decisions. No labels or external action.
    actions=[]
    for t in (0.,1.):
        s=first()
        for _ in range(2):s,_,_=step(s,[t,0.,0.,0.,.25,1.],EMPTY,fn)
        s,v,_=step(s,[0.,.25,0.,0.,.25,.125],EMPTY,fn)
        actions.append(ACTIONS[v[6]])
    check(actions==['ACT','WAIT'])
    # Fixed probes, neither labels nor policy fitting.
    pairs=[]
    for keep in ('slow','ready'):
        outcomes=[]
        before=[]
        for t in (0.,1.):
            s=first()
            if keep=='slow':
                seq=[[t,0.,0.,0.,.25,1.],[1. if t==0 else (Q-decay(8*D))/Q,0.,0.,0.,.25,1.]]
                last=[0.,.5,0.,0.,.25,.125]
            else:
                seq=[[t,0.,0.,0.,1.,48.],[.25,0.,0.,0.,1.,48.]]
                last=[.25,.625,0.,0.,1.,.125]
            for row in seq:s,v,_=step(s,row,EMPTY,fn)
            before.append(s[0])
            s,v,_=step(s,last,EMPTY,fn)
            outcomes.append((ACTIONS[v[6]],v[7]/(20*Q)))
        index=int(keep=='slow')
        check(before[0][index]==before[1][index] and before[0][1-index]!=before[1][1-index])
        check({v[0]for v in outcomes}=={'ACT','WAIT'})
        pairs.append(dict(equal_q31=keep,prior_state=before,actions_margin=outcomes))
    return dict(risk_root=root,local_determinant=jacobian,evidence_thresholds=thresholds,
                same_last_event=actions,ablation_pairs=pairs)

def run():
    p=argparse.ArgumentParser()
    for name in ('cache','deps','previous','ledger'):p.add_argument(name,type=Path)
    args=p.parse_args()
    report=roll(parse(args.previous.read_text()),parse(args.ledger.read_text()))
    inputs,devices,checklist=archives(args.cache)
    with tempfile.TemporaryDirectory()as t:
        pin,dll=build(args.deps,Path(__file__).with_name('risk2.hepta'),Path(t))
        check(pin==FROZEN)
        fn,counts=native(dll)
        controls(fn)
        boundary=dict(counts)
        counts.clear()
        panels=replay(inputs,devices,fn)
        archived=dict(counts)
        counts.clear()
        long=stress(fn)
        long['counts']=dict(counts)
        counts.clear()
        demonstration=witnesses(fn)
        demonstration['counts']=dict(counts)
    report.update(refs=REFS,bytes_new=sum(r[2]for r in REFS[:COUNT]),source_sha256=SRC,native=pin,
                  matches=checklist,panels=panels,archived=archived,boundaries=boundary,
                  numerical_stress=long,observability=demonstration)
    print(canonical(report).decode())

if __name__=='__main__':run()
