"""On-device FP32 full forward and reverse. Manufactured signals only.
Compare fused serial across independent lanes vs parallel within each lane.
"""
import json,time,statistics as st,traceback
from pathlib import Path
import torch
res=dict(schema="hepta.flow.kernels.r6",torch=str(torch.__version__),rows=[],passed=False)
try:
    assert torch.cuda.is_available(),"CUDA unavailable"
    res['device']=torch.cuda.get_device_name()
    import triton
    import triton.language as tl
    res['triton']=triton.__version__
    @triton.jit
    def combine(a,b,c,d):
        return a*c,b*c+d
    @triton.jit
    def serial(F,Y,U,V,P,H,A,B,N:tl.constexpr,T:tl.constexpr,W:tl.constexpr):
        i=tl.program_id(0)*W+tl.arange(0,W)
        p=tl.full((W,),0.,tl.float32)
        h=tl.full((W,),0.,tl.float32)
        for j in range(0,T):
            k=j*N+i
            f=tl.load(F+k)
            y=tl.load(Y+k)
            p=f*(1.-p)
            h=h+p*(y-h)
            tl.store(P+k,p)
            tl.store(H+k,h)
        v=tl.full((W,),0.,tl.float32)
        r=tl.full((W,),0.,tl.float32)
        for j in range(0,T):
            k=(T-1-j)*N+i
            u0=tl.load(P+k-N,mask=k>=N,other=0.)
            v0=tl.load(H+k-N,mask=k>=N,other=0.)
            v+=tl.load(V+k)
            r+=tl.load(U+k)+(tl.load(Y+k)-v0)*v
            pn=tl.load(P+k)
            tl.store(A+k,r*(1.-u0))
            tl.store(B+k,pn*v)
            r=-r*tl.load(F+k)
            v=v*(1.-pn)
    @triton.jit
    def tree(F,Y,U,V,P,H,A,B,T:tl.constexpr,W:tl.constexpr):
        j=tl.arange(0,W)
        k=tl.program_id(0)*T+j
        ok=j<T
        f=tl.load(F+k,ok,0.)
        y=tl.load(Y+k,ok,0.)
        u=tl.load(U+k,ok,0.)
        v=tl.load(V+k,ok,0.)
        _,p=tl.associative_scan((-f,f),0,combine)
        _,h=tl.associative_scan((1.-p,p*y),0,combine)
        tl.store(P+k,p,ok)
        tl.store(H+k,h,ok)
        # Get adjacent entries using single-program register gathers.
        jp=tl.minimum(j+1,W-1)
        jm=tl.maximum(j-1,0)
        nextp=tl.where(j+1<T,tl.gather(p,jp,axis=0),1.)
        nextf=tl.where(j+1<T,tl.gather(f,jp,axis=0),0.)
        hp=tl.where(j>0,tl.gather(h,jm,axis=0),0.)
        pp=tl.where(j>0,tl.gather(p,jm,axis=0),0.)
        _,g=tl.associative_scan((1.-nextp,v),0,combine,reverse=True)
        _,r=tl.associative_scan((-nextf,u+(y-hp)*g),0,combine,reverse=True)
        tl.store(A+k,r*(1.-pp),ok)
        tl.store(B+k,p*g,ok)
    def probe(T,N):
        torch.manual_seed(T*32768+N)
        f=torch.rand(T,N,device="cuda")*.72+.04
        f[:,0]=0;f[:,1]=1;f[:,2]=.999
        y=torch.rand_like(f)*2-1
        u=torch.randn_like(f)
        v=torch.randn_like(f)
        inputs=[f,y,u,v]
        xtrans=[a.T.contiguous() for a in inputs]
        stream=[torch.empty_like(f) for _ in inputs]
        branch=[torch.empty_like(xtrans[0]) for _ in inputs]
        scratch=[torch.empty_like(a) for a in inputs]
        W=triton.next_power_of_2(T)
        def run(i):
            if i==0:serial[(N//32,)](*inputs,*stream,N,T,32,num_warps=1)
            elif i==1:tree[(N,)](*xtrans,*branch,T,W,num_warps=1 if W<=32 else 4)
            else:
                for a,d in zip(inputs,xtrans):d.copy_(a.T)
                tree[(N,)](*xtrans,*branch,T,W,num_warps=1 if W<=32 else 4)
                for a,d in zip(branch,scratch):d.copy_(a.T)
        for i in range(3):run(i)
        torch.cuda.synchronize()
        # Small independently computed double reference includes all extreme lanes.
        ff,yy,uu,vv=(a[:,:32].double() for a in inputs)
        ff.requires_grad_();yy.requires_grad_()
        p=h=0.;ps=[];hs=[]
        for a,b in zip(ff.unbind(),yy.unbind()):
            p=a*(1.-p)
            h=h+p*(b-h)
            ps.append(p);hs.append(h)
        ps=torch.stack(ps);hs=torch.stack(hs)
        d=torch.autograd.grad((ps*uu+hs*vv).sum(),(ff,yy))
        ref=[ps,hs,*d]
        dev=[[float((a[:,:32]-b).abs().max()) for a,b in zip(m,ref)] for m in [stream,scratch]]
        allerr=[float((a-b).abs().max()) for a,b in zip(stream,scratch)]
        ok=all(z<.01 for m in dev+[allerr] for z in m)
        timing=[]
        for r in range(9):
            row=[None]*3
            for i in [(j+r)%3 for j in range(3)]:
                ev=[torch.cuda.Event(enable_timing=True) for _ in range(2)]
                run(i)
                ev[0].record()
                for _ in range(20):run(i)
                ev[1].record()
                ev[1].synchronize()
                row[i]=ev[0].elapsed_time(ev[1])*50.
            timing.append(row)
        return dict(frames=T,lanes=N,max_error_vs_double=dev,max_error_all=allerr,passed=ok,
            us_per_run=timing,median_us=list(map(st.median,zip(*timing))))
    for T,N in [(8,256),(33,256),(256,256),(1024,256),(8,16384),(256,16384)]:
        res['rows'].append(probe(T,N))
    res['passed']=all(z['passed'] for z in res['rows'])
except Exception:
    res['error']=traceback.format_exc()[-2200:]
Path('kernel_r6.json').write_text(json.dumps(res,allow_nan=False))
print(res['passed'])
