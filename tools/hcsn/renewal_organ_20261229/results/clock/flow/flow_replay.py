"""Advance a finite pending-event field. Check at aligned checkpoints against a density method."""
from flow_fixed import *
from flow_io import save,sha
import json,math
def ndtr(x):return .5*math.erfc(-float(x)/math.sqrt(2))
PROFILES=[
 ('fresh',(8,0,0,0)),
 ('mix',(4,1,2,1)),
 ('pending',(0,0,6,2))]
SCHEDULES=[
 ('stationary',(0,)*6),
 ('cut',(0,0,0,0,1,1)),
 ('flip',(1,2,1,2,1,2)),
 ('test',(2,0,1,0,2,1))]
def point(d,r,x):
    # Density at x for a fresh segment after r.
    t=x-r;z=np.maximum(t,1e-70)
    return np.where(t>0,d*np.exp(-(d+float(M)*z)**2/(2*float(S)**2*z))/(float(S)*z*np.sqrt(2*np.pi*z)),0.)
def reference(mix,plan,order):
    z,w=np.polynomial.legendre.leggauss(order)
    x=np.concatenate([(2*j+1+z)/16 for j in range(36)])
    weight=np.tile(w/16,36)
    profile=np.repeat(plan,6*order)
    a,r=np.array(POLICY,dtype=float)[profile].T
    j=sum(b/8*point(float(d),float(h),x)for b,(d,h)in zip(mix,INITIAL))
    for l in range(order,len(x),order):
        block=slice(l,l+order)
        # Block width 1/8 < min delay, so points in this block have no mutual impact.
        j[block]+=point(a[:l],r[:l],x[block,None]-x[None,:l])@(weight[:l]*j[:l])
    return np.cumsum((weight*j).reshape(6,6*order).sum(1))
def fresh(mix):
    def prob(d,t):
        if t<=0:return 0.
        m,s=float(M),float(S)
        return ndtr(-(d+m*t)/(s*np.sqrt(t)))+np.exp(-2*m*d/(s*s))*ndtr(-(d-m*t)/(s*np.sqrt(t)))
    a,r=POLICY[0]
    return np.array([sum(b/8*prob(float(d+i*a),float(F(k*3,4)-h-i*r))
        for b,(d,h)in zip(mix,INITIAL)for i in range(24))for k in range(1,7)])
def seed(table,mix):
    need(sum(mix)==8 and min(mix)>=0,'mix')
    return sum(np.uint64(b*(Q//8))*v for b,v in zip(mix,table))
def advance(table,scratch,policy,start,end,one=False):
    need(0<=start<end<=len(scratch)and 0<=policy<3,'transition')
    n=len(scratch)
    outputs=[]
    row=table[4+policy]
    for pos in range(start,end):
        g=scratch[pos]>>BITS
        outputs.append(int(g.sum()))
        for j,u in enumerate(g):
            if u:
                i=pos+j
                scratch[i:]+=u*row[:n-i]
        need(np.array_equal(g,scratch[pos]>>BITS),'zero lag')
    return outputs
def simulate(tbl,mix,plan,n,one=False):
    # Each origin has a labelled reset even if the right timestamp meets the next policy.
    table=tbl[:,:,(2,)if one else(0,1)].astype('<u8',order='C')
    need(table.shape==(7,int(T*n),1 if one else 2)and not table[4:,0].any(),'table')
    scratch=seed(table,mix)
    out=[];hashes=[];block=3*n//4
    for k,policy in enumerate(plan):
        out.extend(advance(table,scratch,policy,k*block,(k+1)*block,one))
        tail=scratch[(k+1)*block:]
        encoded=tail.tobytes()
        hashes.append(sha(encoded))
        # Persist and reload pending mass. No reset of the current state.
        tail[:]=0
        tail[:]=np.frombuffer(encoded,dtype='<u8').reshape(tail.shape)
    need(np.all(scratch<=Q**2),'cap')
    vals=np.cumsum(np.asarray(out,dtype='i8'))[block-1::block]
    return vals,hashes
def certificate(n,plan,count):
    # Bound for total variation with the integral norm, including quantization.
    a=min(POLICY[i][0]for i in plan);h=min(POLICY[i][1]for i in plan)
    NN=int(T*n)
    norm=F(15,2)/(a*a/(2*S*S))**2
    p=cdfmoment(a,h,T)[0][1]
    amp=F(Z,Z-p)
    m=F(int(count),Q)
    lost=2*NN*(F(101,100)*(1+m)+1)/Q
    curve=norm*(m+lost)/(8*n*n)
    limit=lost+amp*(curve+F(p,Z)*lost)
    return [ceil(y*10**12,1)for y in (lost,curve,limit)]
def run(d,bank):
    refs={};deltas={}
    for name,mix in PROFILES:
        for mode,plan in SCHEDULES:
            allref=[reference(mix,plan,j)for j in (16,32,48,64)]
            delta=[float(np.max(abs(u-v)))for u,v in zip(allref,allref[1:])]
            deltas[name+'-'+mode]=delta
            b=allref[-1];gap=max(delta[1:])
            need(gap<1e-8,'convergence')
            if mode=='stationary':need(np.max(np.abs(fresh(mix)-b))<1e-10,'series')
            refs[name+'-'+mode]=(b.tolist(),gap)
    panels={}
    for n in (32,64,128,256,512):
        file=bank/('flow'+str(n)+'.npy')
        table=np.load(file,allow_pickle=False)
        need(np.array_equal(table,np.stack([weights(a,r,n)for a,r in INITIAL+POLICY])),'bank')
        results=[];peak=[]
        for name,mix in PROFILES:
            for mode,plan in SCHEDULES:
                k=name+'-'+mode
                two,states=simulate(table,mix,plan,n)
                one,_=simulate(table,mix,plan,n,True)
                ref=np.array(refs[k][0])
                gap,err=[float(abs(z/Q-ref).max())for z in (two,one)]
                cert=certificate(n,plan,two[-1])
                need(gap<=cert[-1]*1e-12,'bound')
                peak.append([gap,err,cert[-1]*1.e-12])
                results.append(dict(name=k,mass=two.tolist(),single=one.tolist(),two_error=gap,
                    single_error=err,certificate_e12=cert,states=states))
        print(n,np.max(peak,axis=0),flush=True)
        panels[str(n)]=dict(weights=sha(file.read_bytes()),bytes=file.stat().st_size,
            states=16*int(T*n),tests=results)
    save(d,'flow_replay.json',dict(refs=refs,deltas=deltas,panels=panels))
