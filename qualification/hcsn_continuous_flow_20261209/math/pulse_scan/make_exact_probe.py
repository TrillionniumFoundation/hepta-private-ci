"""Make the independently runnable R7 GPU probe from R6."""
from pathlib import Path
def generate():
    s=Path(__file__).with_name('kernel_probe.py').read_text()
    def replace(x,y):
        nonlocal s
        assert s.count(x)==1,x
        s=s.replace(x,y)
    replace('hepta.flow.kernels.r6','hepta.flow.exact.kernels.r7')
    replace('kernel_r6.json','kernel_r7.json')
    replace('        for j in range(0,T):\n            k=j*N+i','        q=tl.full((W,),0.,tl.float32)\n        for j in range(0,T):\n            k=j*N+i')
    replace('h=h+p*(y-h)','h=h+f*(q-h)+p*y\n            q=p*y')
    replace('        for j in range(0,T):\n            k=(T-1-j)*N+i','        extra=tl.full((W,),0.,tl.float32)\n        for j in range(0,T):\n            k=(T-1-j)*N+i')
    replace('            r+=tl.load(U+k)+(tl.load(Y+k)-v0)*v','''            yt=tl.load(Y+k)
            y0=tl.load(Y+k-N,mask=k>=N,other=0.)
            a=v+extra
            r+=tl.load(U+k)+yt*a''')
    replace('tl.store(A+k,r*(1.-u0))','tl.store(A+k,r*(1.-u0)+(u0*y0-v0)*v)')
    replace('tl.store(B+k,pn*v)','tl.store(B+k,pn*a)')
    replace('v=v*(1.-pn)','extra=tl.load(F+k)*v\n            v=v-extra')
    replace('_,h=tl.associative_scan((1.-p,p*y),0,combine)','''qm=tl.where(j>0,tl.gather(p*y,tl.maximum(j-1,0),axis=0),0.)
        _,h=tl.associative_scan((1.-f,p*y+f*qm),0,combine)''')
    replace('_,g=tl.associative_scan((1.-nextp,v),0,combine,reverse=True)','''_,g=tl.associative_scan((1.-nextf,v),0,combine,reverse=True)
        a=g+nextf*tl.gather(g,jp,axis=0)''')
    replace('u+(y-hp)*g','u+y*a')
    replace('r*(1.-pp),ok','r*(1.-pp)+(qm-hp)*g,ok')
    replace('p*g,ok','p*a,ok')
    replace('p=h=0.;ps=[];hs=[]','p=active=held=0.;ps=[];hs=[]')
    replace('h=h+p*(b-h)','active=(1.-a)*active+held\n            held=p*b\n            h=active+held')
    replace('        nextp=tl.where(j+1<T,tl.gather(p,jp,axis=0),1.)\n','')
    replace('[(8,256),(33,256),(256,256),(1024,256),(8,16384),(256,16384)]','[(1,256),(8,256),(33,256),(256,256),(1024,256),(8,16384),(256,16384)]')
    replace('W=triton.next_power_of_2(T)','W=max(8,triton.next_power_of_2(T))')
    compile(s,'exact','exec')
    return s
if __name__=='__main__':
    import sys
    Path(sys.argv[1]).write_text(generate())
