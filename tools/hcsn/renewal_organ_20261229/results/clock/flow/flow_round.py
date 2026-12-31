"""CDF-balanced integer assignment and retained rounding residual for bounded event grids."""
from flow_replay import *
def balanced(d,r,n):
    size=int(T*n)
    prior=0
    m,g=cdfmoment(d,r,F(0))
    out=[]
    for j in range(size):
        w,h=cdfmoment(d,r,F(j+1,n))
        total=sub(w,m)
        right=sub(times(sub(h,g),F(n)),times(total,F(j)))
        coords=[sub(w,right),w]
        codes=[]
        for l,u in coords:
            v=max(prior,(l*Q+Z//2)//Z)
            need(0<=v<=Q and 100*(u*Q-v*Z)<=51*Z and 100*(v*Z-l*Q)<=51*Z,'prefix')
            codes.append(v-prior)
            prior=v
        out.append(codes)
        m,g=w,h
    return np.asarray(out,dtype='<u4')
def move(w,source,out,start,end,carry,active):
    # Inputs to multiply-adds are at most Q+small. Verify all raw integer additions.
    for i in range(start,end):
        row=[]
        for k in range(2):
            value=int(source[i,k])
            need(value<=2**63-Q,'lane')
            emit,carry0=divmod(value+(carry if active else 0),Q)
            if active:carry=carry0
            row.append(emit)
        need(sum(row)<=Q,'capacity')
        out[i]=sum(row)
        for off,v in enumerate(row):
            if not v:continue
            t=source[i+off:]
            a=w[:len(t)]
            # v<=Q and w<=Q imply addend<=2^62, so check room for it.
            need(int(t.max(initial=0))<=2**63-Q,'scratch')
            t+=np.uint64(v)*a
    return carry
def compute(bank,mix,plan,n,active):
    size=int(T*n)
    mem=seed(bank[:4],mix)
    need(mem.shape==(size,2) and mem.flags.c_contiguous and mem.dtype==np.dtype('<u8'),'layout')
    out=np.zeros(size,'<u4')
    carry=Q//2 if active else 0
    states=[]
    for j,p in enumerate(plan):
        l,r=size*j//6,size*(j+1)//6
        carry=move(bank[p+4],mem,out,l,r,carry,active)
        packet=int(carry).to_bytes(8,'little')+mem[r:].tobytes()
        states.append(sha(packet))
        mem[r:]=0
        carry=int.from_bytes(packet[:8],'little')
        mem[r:]=np.frombuffer(packet[8:],dtype='<u8').reshape(-1,2)
    return np.cumsum(out.astype('i8'))[size//6-1::size//6],states
def bound(n,plan,q):
    a=min(POLICY[i][0]for i in plan);h=min(POLICY[i][1]for i in plan)
    switch=sum(i!=j for i,j in zip(plan,plan[1:]))
    p=F(cdfmoment(a,h,T)[0][1],Z)
    amp=1/(1-p)
    A=a*a/(2*S*S)
    D=1/A
    norm=F(15,2)/(A*A)
    m=F(int(q),Q)
    # Exact grid resolvent, adjoint variation, then continuous-to-grid residual.
    e=(F(1,2)+F(51,100)*(1+m))/Q
    disc=e*(1+amp*(T*D+p*switch))
    lam=amp*norm/(8*n*n)
    need(lam<1,'absorb')
    limit=(disc+lam*m)/(1-lam)
    return [ceil(z*10**12,1)for z in (disc,limit)]
def run_round(d,bank,ref,lock):
    raw=ref.read_bytes()
    need(sha(raw)==lock,'reference')
    report=json.loads(raw)
    cases={}
    for n in (32,64,128,256,512):
        unit=report['panels'][str(n)]
        oldfile=bank/('flow'+str(n)+'.npy')
        need(sha(oldfile.read_bytes())==unit['weights'],'old')
        prior=np.ascontiguousarray(np.load(oldfile,allow_pickle=False)[:,:,:2],dtype='<u8')
        new=np.stack([balanced(a,r,n)for a,r in INITIAL+POLICY])
        path=d/('balanced'+str(n)+'.npy')
        with path.open('xb')as f:np.save(f,new,allow_pickle=False)
        new=new.astype('<u8')
        need(not new[4:,0].any()and np.all(new.sum((1,2))<=Q),'lags')
        rows=[];peak=[]
        for name,mix in PROFILES:
            for mode,plan in SCHEDULES:
                k=name+'-'+mode
                x=next(q for q in unit['tests']if q['name']==k)
                baseline=np.array(x['mass'])
                a,_=compute(prior,mix,plan,n,True)
                b,_=compute(new,mix,plan,n,False)
                c,states=compute(new,mix,plan,n,True)
                arr=[float(abs(y/Q-report['refs'][k][0]).max())for y in [baseline,a,b,c]]
                cert=bound(n,plan,c[-1])
                need(arr[-1]<=cert[-1]*1.e-12,'proof')
                peak.append(arr+[cert[-1]*1.e-12])
                rows.append(dict(name=k,error=arr,final=c.tolist(),states=states,cert_e12=cert))
        print(n,np.max(peak,axis=0),flush=True)
        cases[str(n)]=dict(tests=rows,weights=sha(path.read_bytes()),bytes=path.stat().st_size)
    save(d,'flow_round.json',dict(source=lock,cases=cases))
