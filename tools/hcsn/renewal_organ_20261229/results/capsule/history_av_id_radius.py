"""A sufficient relative-distortion bound and integer examples at its edge. No external data."""
from fractions import Fraction as F
import hashlib,json,sys,runpy
from pathlib import Path
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def need(x):
    if not x:raise ValueError("timing radius")
p=P/"history_av_id_run.py"
need(sha(p.read_bytes())=="5d65908e0052c0994bdfc991e3833ce155c5e2693eb39b90ac9c022450864a0c")
run=runpy.run_path(str(p))
model=run["model"]
np=run["np"]
goal=F(113,170)
def scores(native):
    counts={0:0,1:0}
    tests=0
    for m in range(6,256):
        q=m-max(2,m//3)
        need(q<=170)
        boundary=F(2*q-1,510)
        counts[q%2]+=1
        for a in (-1,0,1):
            s=boundary+F(a,10**15)
            r=round(s*255)
            expected=a>0 or (a==0 and q%2==0)
            need((r>=q)==expected)
            need((native.mass(r+255,0,m+255,510)>0)==expected)
            need((native.mass(0,r+255,510,m+255)>0)==expected)
            tests+=2
    need(round(goal*255)==170)
    return dict(odd=counts[1],even=counts[0],checks=tests)
def score(p,q):
    return F((2*p*q+2*p*p)**2,(2*q*q+3*p*p)**2)
def neighbors(maxden):
    low=high=None
    for q in range(1,maxden+1):
        a,b=q,5*q//4+1
        while a+1<b:
            i=(a+b)//2
            if score(i,q)<goal:a=i
            else:b=i
        if low is None or low[0]*q<a*low[1]:low=a,q
        if b*4<=5*q and (high is None or high[0]*q>b*high[1]):high=b,q
    need(score(*low)<goal<score(*high))
    return low,high
def inverse(x):
    v=np.zeros(34,np.int64)
    for t,b in enumerate(x):
        v[t+4]=b-v[t+2]-2*v[t+3]
    need(np.array_equal(x,v[2:28]+2*v[3:29]+v[4:30]))
    return v
def samples(p,q):
    m=np.zeros(34,np.int64)
    for i,g in enumerate((q,p,p,p,q)):
        m[4*i]=g
        m[4*i+2]=-g
    v=inverse(m[:26])
    a=np.roll(m,8)
    # Query contrast is a square wave. Make the calibration contrast different.
    z=np.where(np.arange(34)%8<4,17,-17)
    y=np.roll(z,4)
    r=inverse(z[:26])
    query=np.stack((v+r,v-r,a+y,a-y),1)
    r0=inverse(np.roll(z,1)[:26])
    y0=np.roll(y,1)
    source=np.stack((v-r0,v+r0,a-y0,a+y0),1)
    need(max(abs(x).max()for x in (source,query))<=393216)
    return source,query

def example(link,p,q):
    src,x=samples(p,q)
    s,r,d=model["signal"](src),model["signal"](x),model["direction"](x)
    uv,y=model["views"](x,1)
    c=model["tap"]["signed"](uv,y[4])
    need(s==r and c==score(p,q)and s[4]==round(255*c)and s[8]==255)
    need(d[4]>0 and d[8]<0)
    code,mask,w=link.execute(s,r,d,x)
    need((code,mask,w)==model["select"](s,r,d,run["PARAM"]))
    need(code==(0 if c<goal else 2))
    need(mask==(256 if c<goal else 272))
    need(model["read"](d,w)==(-1 if c<goal else 1))
    return dict(p=p,q=q,score=str(c),squared_radius=str(1-c),gap=float(c-goal),max_field=int(max(abs(z).max()for z in (src,x))),
            curve=r,dots=d,mask=mask,status=code,weights=w)
def main(lib,out):
    native=run["kernel"]["load"](lib,run["meta"])
    link=run["Link"](native)
    tests=scores(native)
    a,b=neighbors(25600)
    print(tests,a,b,flush=True)
    examples=[example(link,*z)for z in (a,b)]
    print(examples,flush=True)
    run["emit"](out,dict(tests=tests,examples=examples,link=link.receipt(),
                        radius_squared="57/170",source=sha(Path(__file__).read_bytes())))
if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
