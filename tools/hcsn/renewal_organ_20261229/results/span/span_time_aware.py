"""CPU-only query-neutral clock certificate for the original HCSN affine coefficients."""
from pathlib import Path
import sys,hashlib,math,os,json,itertools,functools
os.environ.update(CUDA_VISIBLE_DEVICES='',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
import torch
torch.set_num_threads(1)
PINS={'model.py':'3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3',
      'config.py':'82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e'}
C=3/16
def load(root):
    for n,h in PINS.items():assert hashlib.sha256((root/n).read_bytes()).hexdigest()==h
    sys.path.insert(0,str(root))
    import config,model
    assert Path(model.__file__).resolve()==root/'model.py'
    cfg=config.HCSNConfig()
    assert (cfg.dt_min,cfg.dt_max,cfg.rms_eps,cfg.scan_mode)==(.05,1.,1e-6,'sequential')
    return model
def logit(t):
    return math.log((t-.05)/(1-t))
def lift(profile,key):
    if key=='A':return 32.,0.
    if key=='B':return -1.,0.
    if key=='R':return -32.,0.
    if key=='Q':return -32.,0. if profile=='snapshot'else -128.
    if key=='G':return -32.,logit(.85) if profile=='unit' else logit(.35) if profile=='slow' else 0.
    if key=='C':return -32.,logit(.275) if profile in ('debt','packet') else lift(profile,'G')[1]
    if key=='P'and profile=='snapshot':return -32.,0.
    if key=='X':return -32.,logit(.90)
    if key in ('U','V','P'):return -32.,dict(U=logit(.075),V=logit(.600),P=-128.)[key]
    raise ValueError(key)
def input_row(profile,key,width):
    z=torch.zeros(32,dtype=torch.float32)
    if key=='Q':
        z[:14]=-1;z[31]=1
    else:
        z[14]=1
        z[19 if key=='A'else 20 if key=='B'else 18]=1
        z[21:31]=1
        if key=='C'and profile=='debt':z[15]=1;z[30]=0
        if key=='R'and profile in ('slow','unit'):z[16]=1;z[18]=0
        if key in ('U','V','P','X'):
            z[18]=0;z[dict(U=15,V=16,P=17,X=15)[key]]=1
    assert z.abs().max()<=1
    x=z*torch.tensor(math.sqrt(width)/8,dtype=torch.float32)
    return x*torch.rsqrt(x.square().sum()/width+1e-6)
def weights(profile,width):
    f=input_row(profile,'G',width)[14]
    fq=input_row(profile,'Q',width)[31]
    d=torch.zeros(32);d[19]=64/f;d[20]=31/f
    t=torch.zeros(32);t[31]=0. if profile=='snapshot'else -128/fq
    if profile=='debt':t[15]=logit(.275)/f
    if profile=='packet':
        for i,key in enumerate(('U','V','P'),15):t[i]=lift(profile,key)[1]/f
    if profile=='slow':t[18]=logit(.35)/f
    if profile=='unit':
        for i,key in ((15,'X'),(17,'P'),(18,'G')):t[i]=lift(profile,key)[1]/f
    return d,t
def coefficients(model,profile,width):
    keys=['A','B','R','Q','G']+(['U','V','P'] if profile=='packet'else ['X','P']if profile=='unit'else ['P']if profile=='snapshot'else['C'])
    d,t=weights(profile,width)
    x=torch.stack([input_row(profile,k,width)for k in keys])
    drive=x@d-32;time=x@t
    rows=model.affine_coefficients(drive.repeat(64),time.repeat(64),.05,1.)
    rec={}
    for j,key in enumerate(keys):
        row=[]
        for n in ('db','g','rb','da','ra','dt'):
            v=rows[n][j::len(keys)]
            assert (v==v[0]).all()
            row.append(float(v[0]))
        rec[key]=tuple(row)
        assert abs(float(drive[j])-lift(profile,key)[0])<1e-4
        assert abs(float(time[j])-lift(profile,key)[1])<1e-4
    return rec,{str(i):float(t[i])for i in range(len(t)) if t[i]}
def hull(intervals):
    return min(x[0]for x in intervals),max(x[1]for x in intervals)
def inside(a,b):return b[0]<=a[0]<=a[1]<=b[1]
def as32(v):return float(torch.tensor(v,dtype=torch.float32))
BOX=as32(1.001)
class Bound:
    def __init__(self,model,profile,width):
        self.profile=profile
        self.c,self.w=coefficients(model,profile,width)
        self.min_gap=0 if profile=='snapshot'else 1 if profile=='unit' else 2 if profile=='packet'else 12
        self.write=(12,24)if profile=='slow'else(6,16)
        self.reset=48 if profile=='unit'else 24
        self.raw,self.rr=((as32(.14),as32(.8)),(as32(.30),BOX))if profile=='tight'else((0.,BOX),(0.,BOX))
        for k in self.c:
            assert min(self.c[k])>=0
            s=self.step(k,self.raw,self.rr)
            assert inside(s[0],self.raw)and inside(s[1],self.rr)
    @functools.lru_cache(None)
    def step(self,k,b,r):
        d,g,c,a,f,t=self.c[k]
        x=torch.tensor(b,dtype=torch.float32);y=torch.tensor(r,dtype=torch.float32)
        x,y=d*x+g*y+c,a*y+f
        return tuple(x.tolist()),tuple(y.tolist())
    @functools.lru_cache(None)
    def run(self,b,k,n):
        r=self.rr
        for _ in range(n):b,r=self.step(k,b,r)
        return b
    def plan(self,k):
        if self.profile=='snapshot':return [('G',k)]
        if self.profile=='unit':
            n=min(k,12)
            return [('X',n-1),('P',13-n),('G',k-n)]
        if self.profile!='packet':
            assert k>=12
            return [('C',1),('G',k-1)]
        n=min(k,12)
        assert n>=2
        # G,U,V,P have nominal duration (21,3,24,2)/40.
        # Twelve controls consume exactly (21n-10)/40 in total.
        for g in reversed(range(13)):
            for u in range(13-g):
                for v in range(13-g-u):
                    p=12-g-u-v
                    if 21*g+3*u+24*v+2*p==21*n-10:
                        return [('G',g),('U',u),('V',v),('P',p),('G',k-n)]
        raise ValueError(k)
    def within(self,b,k):
        for key,n in self.plan(k):b=self.run(b,key,n)
        return b
    def read(self,b):return b if self.profile=='snapshot'else self.run(b,'Q',5)
    def prove(self):
        # Dynamic programming over genuine age. q ranges are post-query intervals.
        live=[]
        expired=[self.run(self.raw,'R',self.reset)]
        for k,ticks in zip(('A','B'),self.write):
            start=self.run(self.raw,k,ticks)
            post=[]
            for n in range(17):
                branches=[self.run(start,'G',n)]
                for i in range(n-max(self.min_gap,1)+1):branches.append(self.within(post[i],n-i))
                post.append(self.read(hull(branches)))
            live.append(hull(post))
            expired.append(self.run(start,'G',17))
            for i,q in enumerate(post):
                for g in range(max(17-i,self.min_gap),12):expired.append(self.within(q,g))
                expired.append(self.within(q,max(17-i,12)))
        unknown=hull(expired)
        for steps in range(100):
            cases=[self.run(unknown,'G',1)]
            cases.extend(self.within(self.read(unknown),g)for g in range(self.min_gap,13))
            if all(inside(x,unknown)for x in cases):break
            unknown=hull([unknown,*cases])
        else:raise ArithmeticError('not closed')
        seen=self.read(unknown)
        separated=live[1][1]<seen[0]<=seen[1]<live[0][0]
        th=(as32((live[0][0]+seen[1])/2),as32((seen[0]+live[1][1])/2))
        margin=min(live[0][0]-th[0],th[0]-seen[1],seen[0]-th[1],th[1]-live[1][1])
        return dict(A=live[0],B=live[1],unknown=seen,unknown_steps=steps,ok=separated,
                    thresholds=th,margin=margin,time=self.w,dt={str(k):v[-1]for k,v in self.c.items()})
    def point(self,k,n,first,second):
        b=r=(.5,.5)
        for key,count in [('R',24),(k,self.write[int(k=='B')]),('G',n)]:
            for _ in range(count):b,r=self.step(key,b,r)
        seq=[]
        for key,count in first+second:
            for _ in range(count):b,r=self.step(key,b,r)
            seq.append((b[0],r[0]))
        return seq[-1]
    def failure(self):
        # A physical delay required by resynchronization, but no external age.
        assert self.c['P']==self.c['Q']
        def value(age,m):return self.point('A',age,[('Q',5)],[('P',17*m)])
        just=value(0,0)
        age17=value(17,0)
        for i in range(1,160):
            now,old=value(0,i),value(17,i)
            if now==old:
                return dict(first_collision=i,initial=just,expired=age17,same=now)
        raise ValueError('missed collapse')

def collision(model,width):
    """Equal total length, different ages, the same old 41 control frames and query masks."""
    a=Bound(model,'packet',width)
    assert a.c['P']==a.c['Q']
    states=[]
    for i in range(18):
        b=r=(.5,.5)
        for key,n in [('R',24),('G',17-i),('A',6),('G',i),('Q',5)]:
            for _ in range(n):b,r=a.step(key,b,r)
        states.append((b[0],r[0]))
    counts=[]
    for n in range(120):
        counts.append(len(set(states)))
        if counts[-1]==1:break
        last=[]
        for x,y in states:
            b=(x,x);r=(y,y)
            for k in 'P'*12+'Q'*5:b,r=a.step(k,b,r)
            last.append((b[0],r[0]))
        states=last
    assert counts[0]==18 and counts[-1]==1
    signatures={tuple(age+t<=16 for t in range(18))for age in range(18)}
    assert len(signatures)==18
    return dict(counts=counts,zero_gap_queries=n,common=states[0],distinct_age_responses=len(signatures))

def probes(bound):
    """Return genuine events and terminal masks. Only the evaluator reads targets."""
    if bound.profile=='snapshot':gaps=[0,1,2,3,7,11,12,16,17,20,28]
    elif bound.profile=='unit':gaps=list(range(1,18))
    elif bound.profile=='packet':gaps=list(range(2,18))
    else:gaps=list(range(12,18))
    # All two-query positive-age cases; include repeated queries at the minimum gap.
    for value in ('A','B'):
        for gap in gaps:
            yield value,[max(0,16-gap),gap,bound.min_gap,17]
        yield value,[0]+[bound.min_gap]*20
        yield value,[16]+[bound.min_gap]*20
        yield value,[17,21]
    if bound.profile=='snapshot':
        yield 'A',[16]+[0]*64+[1,0,0]
        yield 'B',[16]+[0]*64+[1,0,0]
def schedule(a):
    keys=[]
    reads=[]
    targets=[]
    def push(k,n):keys.extend([k]*n)
    def query(value,age):
        reads.append(len(keys))
        targets.append((1 if value=='A'else 2)if age<=16 else 0)
        push('Q',5)
    push('R',a.reset)
    for value,gaps in probes(a):
        push('R',a.reset)
        query(value,17)
        # Ensure the prior query is followed by >=12 controls, padding BEFORE a fresh overwrite.
        ticks=a.write[int(value=='B')]
        push('R',max(0,12-ticks))
        push(value,ticks)
        age=0
        for i,g in enumerate(gaps):
            if not i:plan=[('G',g)]
            else:plan=a.plan(g)
            for k,n in plan:push(k,n)
            if i and a.profile=='snapshot':push('P',max(0,12-g))
            age+=g
            query(value,age)
    return keys,reads,targets

def reference_weights(model,layers):
    cost=(1,2,4,8,16,-5,-8,4,1,-128)
    drive=torch.full((5,5,1),-32.)
    for i in range(4):drive[i,i,0]=32
    q=model.affine_coefficients(drive,torch.zeros_like(drive),.05,1.)
    x=torch.full((5,1),.5)
    b,_=model.renewal_scan(q,(x,x),'sequential')
    y=6*(b[:,-1,0]-.375)
    w=[c*math.sqrt(layers)/float(y[i]-y[4]) for i in range(4)for c in cost]
    w.append(-math.fsum(w))
    return torch.tensor(w),cost

def test_model(model,width,layers,kind,measure):
    import time,statistics
    t0=Bound(model,kind,width)
    report=t0.prove()
    assert report['ok']
    cfg=__import__('config').HCSNConfig(width=width,layers=layers)
    keys,reads,targets=schedule(t0)
    n=len(reads)
    mapping={k:input_row(kind,k,width)for k in t0.c}
    f=mapping['G'][14];fq=mapping['Q'][31]
    control=torch.stack([mapping[k]for k in keys])
    pulse=torch.zeros((n,5,32))
    pulse[:,:,:14]=-1;pulse[:,:,31]=1
    masks=torch.randint(0,1024,(n,4),generator=torch.Generator().manual_seed(921007))
    masks[::7]=608
    signs=2*((masks[:,:,None]>>torch.arange(10))&1)-1
    pulse[:,:4,:10]=signs
    for j in range(4):pulse[:,j,10+j]=1
    control[torch.tensor(reads)[:,None]+torch.arange(5)]=pulse*fq
    # Frozen 41 differential rows, plus one time-aware row.
    drive=torch.zeros(42,32)
    time_weight=torch.zeros_like(drive)
    inv=math.sqrt(15/64+1e-6)*8/math.sqrt(width)
    for j in range(4):
        for k in range(10):
            drive[10*j+k,k]=32*inv
            drive[10*j+k,10+j]=32*inv
    drive[:41,14]=torch.tensor({1024:3.534128189086914,2048:2.4990057945251465,2560:2.2351787090301514}[width])
    drive[41],time_weight[41]=weights(kind,width)
    z=control@drive.T-32
    time_pre=control@time_weight.T
    act=model.affine_coefficients(z[None],time_pre[None],cfg.dt_min,cfg.dt_max)
    assert (z[torch.tensor([k!='Q'for k in keys]),:41]-.64678955078125).abs().max()<1e-4
    # Check that the exact per-key certificates apply to the actual full-row computation.
    for k in t0.c:
        idx=torch.tensor([i for i,e in enumerate(keys)if e==k])
        if idx.numel()==0:continue
        for j,name in enumerate(('db','g','rb','da','ra','dt')):
            assert (act[name][0,idx,41]==t0.c[k][j]).all(),(width,k,name)
    ini=torch.full((1,42),.5)
    # Explicit caller-side bypass, never attributed to an unmodified model.
    # Use an identity affine update on the memory coordinate only for P and Q.
    identity=torch.tensor([k in ('Q','P')for k in keys])
    if kind=='snapshot':
        for name in ('db','g','rb','da','ra'):
            act[name][0,identity,41]=float(name in ('db','da'))
    def timed():
        b,r=model.renewal_scan(act,(ini,ini),'sequential')
        p=torch.tensor(reads)+4
        return b[0,p,:41],b[0,p,41]
    sample=[]
    for j in range(3 if measure else 1):
        t=time.process_time_ns();wall=time.perf_counter_ns()
        read,new=timed()
        sample.append((time.process_time_ns()-t,time.perf_counter_ns()-wall))
    if kind=='snapshot':
        # Cross-check a literal separate stream of committed positions, with
        # no query or padding applied and no dependence on any expected value.
        maps={name:act[name][:,~identity,41:42]for name in ('db','g','rb','da','ra')}
        bx,_=model.renewal_scan(maps,(ini[:,:1],ini[:,:1]),'sequential')
        ix=(~identity).to(torch.long).cumsum(dim=0)[torch.tensor(reads)]-1
        assert (new==bx[0,ix,0]).all()
    w,cost=reference_weights(model,layers)
    scores=6*(read-.375)@w*torch.tensor(layers**-.5)
    ideal=(((masks[:,:,None]>>torch.arange(10))&1)@torch.tensor(cost)).sum(1)
    old_errors=int((torch.round(scores)!=ideal).sum())
    hi,lo=report['thresholds']
    answer=torch.where(new>hi,1,torch.where(new<lo,2,0))
    gold=torch.tensor(targets)
    assert (answer==gold).all(),(kind,width,int((answer!=gold).sum()))
    h=6*(new-.375)
    via_h=torch.where(h>6*(hi-.375),1,torch.where(h<6*(lo-.375),2,0))
    assert (via_h==gold).all()
    assert old_errors==0,(kind,width,old_errors)
    out=dict(events=len(keys),queries=n,positive=int((gold>0).sum()),old_wrong=old_errors,
         position_wrong=int((answer!=gold).sum()),h_wrong=int((via_h!=gold).sum()),
         peak=float(abs(scores-ideal).max()),control=float(z[0,0]))
    if measure:out['microseconds_per_query']=[round(statistics.median(v[i]for v in sample)/1000/n,4)for i in range(2)]
    return out

def main(root,measure=False):
    model=load(root)
    results={}
    for k in ('debt','tight','slow','packet','unit','snapshot','naive'):
        by={}
        for width,layers in ((1024,24),(2048,30),(2560,38)):
            a=Bound(model,k,width)
            bounds=a.prove()
            if k!='naive':
                bounds['run']=test_model(model,width,layers,k,measure)
            by[width]=bounds
        results[k]=by
    packet=Bound(model,'packet',1024)
    return dict(torch=str(torch.__version__),source=PINS,results=results,
                 collapse={w:collision(model,w)for w in (1024,2048,2560)},
                 packet={g:packet.plan(g)for g in range(2,13)})
if __name__=='__main__':
    assert __debug__
    print(json.dumps(main(Path(sys.argv[1]).resolve(),'--time'in sys.argv[2:]),sort_keys=True,separators=(',',':')))
