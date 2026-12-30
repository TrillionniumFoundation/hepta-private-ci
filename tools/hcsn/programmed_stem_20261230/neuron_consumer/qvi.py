"""Separate scalar reference for the four uncoupled two-cell columns in driver.rs."""
import base64,functools,hashlib,math,struct
from itertools import product

Q=1<<24
K=(math.sqrt(.25+.0625)-.5)/.0625
DT=.0125
GAIN=math.log1p(math.exp(-4))
DELAY=math.exp(-.05)
BINS=range(40)
WAIT=[math.exp(-.5*(j+.5)*DT) for j in range(8)]


def sign(x,j):
    return 1 if x&(1<<j) else -1


def qvi_bytes(alpha):
    shapes=((2,4,5,20),(1,8,1,8),(2,8,2,16),(1,24,1,24),(1,8,1,8),(2,8,10,80),(1,10,1,10))
    head=struct.pack('>8s5I6H',b'HCSNQ001',1,1,7,166,1,8,4,5,10,40,8)
    head+=struct.pack('<11d',-.5,.25,.5,1.,.2,.1,-.45,-.05,1.5,2.,.05)
    head+=b''.join(struct.pack('>3HI',*s) for s in shapes)
    w=[2.*(j==i)+.02*(j==4) for i in range(4) for j in range(5)]
    w+=[0.]*8+[-4.]*16+[.5]*8+[6.*(i==j) for i in range(4) for j in range(4)]+[0.]*8
    w+=[s*sign(c,j) for s in (-alpha,1.) for j in range(4) for c in range(10)]+[0.]*10
    return head+struct.pack('<166d',*w)


def memory_bytes():
    w=[24576 if i<32 and i%4==j else 0 for i in range(34) for j in range(4)]
    w+=[4096*(sign(c,j) if j<4 else -3) for j in range(5) for c in range(10)]
    return struct.pack('<8s4H2I',b'HMCELL3\0',1,33,4,10,4096,len(w))+struct.pack('<186h',*w)


def payload():
    return {k:base64.b64encode(x).decode() for k,x in [('HCSNQ001',qvi_bytes(2.25)),('HMCELL3',memory_bytes())]}


def call(x):
    return 2/K*(K*x+math.expm1(-K*x))


def risk(x):
    y=math.exp(-K*x)
    return y*(2-y)


CALL=[call(.05*(i+.5))/call(2.) for i in BINS]
RISK=[risk(.05*(i+.5)) for i in BINS]


def deposit(boundary):
    z=(.2-boundary)/.05-.5
    i=math.floor(z)
    f=z-i
    raw=[0.]*40
    raw[i-1:i+3]=[(1-f)**3,3*f**3-6*f**2+4,-3*f**3+3*f**2+3*f+1,f**3]
    return [v/sum(raw) for v in raw]


def evolve(st,drive):
    b,p,q,escape=st
    gap=.2-b
    reset=risk(gap)
    amp=-math.expm1(-.05)/(1-DELAY*reset)
    value=2*(b+.0625*K)
    rho=value+call(gap)
    c=math.fsum(x*y for x,y in zip(p,CALL))
    c+=sum(z*(w*rho-value)/call(2.) for z,w in zip(q,WAIT))
    r=amp*(math.fsum(x*y for x,y in zip(p,RISK))+reset*sum(z*w for z,w in zip(q,WAIT)))
    # z is the signed coordinate of the boundary about the middle.
    z=5*(b+.25)
    v=1.5*(.2*math.tanh(.5*(drive+.5*z+GAIN*(r-c)))-.25-b)
    bn=b+v*DT
    left=12.5+10*(.5+v)
    right=25-left
    inj=deposit(bn)
    pn=[]
    for k in BINS:
        outgoing=(left if k else 25)+(right if k<39 else 25)
        flux=(p[k-1]*right if k else 0)+(p[k+1]*left if k<39 else 0)
        pn.append(p[k]+DT*(flux-outgoing*p[k])+inj[k]*q[0])
    qn=q[1:]+[25*DT*p[0]]
    esc=escape+25*DT*p[39]
    if min(pn+qn)<-2e-14 or abs(sum(pn)+sum(qn)+esc-1)>1e-10:
        raise ArithmeticError('phase mass')
    return bn,pn,qn,esc


@functools.lru_cache(maxsize=1024)
def column(start,finish,width,blank,noise,shift):
    low=high=(-.25,deposit(-.25),[0.]*8,0.)
    result=[]
    for signal in (start,finish,None):
        for j in range(width if signal else blank):
            x=signal+noise*((shift+7*j)%23-11)/11 if signal else 0.
            d=2*x+(.02*sign(j,0) if signal else 0.)
            high=evolve(high,30*(low[0]+.25))
            low=evolve(low,d)
            result.append(5*(high[0]+.25))
    return math.fsum(result)/len(result),result[-1]


def quant(x):
    return math.copysign(math.floor(abs(x)*Q+.5),x)


def replay(panel):
    w=panel['width']
    blank=panel['blank']
    noise=panel['noise']
    h=hashlib.sha256()
    margin=100.
    for a,b in product(range(16),repeat=2):
        inputs=[]
        for j in range(4):
            shift=(a*13+b*31+j*17)%23 if noise else 0
            mean,last=column(sign(a,j),sign(b,j),w,blank,noise,shift)
            margin=min(margin,sign(b,j)*(last-2.25*mean))
            z=math.trunc((4*quant(last)-9*quant(mean))/2)
            inputs.append((z+2048)//4096)
        clipped=[max(-4096,min(4096,v*48)) for v in inputs]
        mask=sum((1<<c) for c in range(10) if sum(v*sign(c,j) for j,v in enumerate(clipped))>=3*4096)
        h.update(struct.pack('<33hI',*(inputs*8),0,mask))
    if h.hexdigest()!=panel['q12_readouts_digest'] or abs(margin-panel['min_signed_feature'])>1e-12:
        raise ArithmeticError('scalar replay disagreement')
    return h.hexdigest()
