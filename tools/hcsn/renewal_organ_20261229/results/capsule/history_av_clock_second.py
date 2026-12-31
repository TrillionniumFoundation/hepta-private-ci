"""Recount degree nine via an independent sweep, negative representatives and exact lane evaluation."""
import runpy,os,tempfile,sys,subprocess,hashlib,struct,math,json
from fractions import Fraction as F
from pathlib import Path
P=Path(__file__).resolve().parent

def sha(b):return hashlib.sha256(b).hexdigest()
def check(q):
    if not q:raise ValueError("second sweep")

driver=P/"history_av_clock_event.py"
check(sha(driver.read_bytes())=="5f6855c922bc5b4c824c66e9c4f36bb360231a28fbf6f24c0da8822d66fb815f")
event=runpy.run_path(str(driver))
table=event["model"].TABLE
check(sha(table.tobytes())=="975b0f165a71f5026aa038f0a5c78a8d9c29b3ddc68cd68c3980f9c9786413e5")
D=1<<76
def coeff(x):
    v=F(float(x))*D
    check(v.denominator==1 and not v.numerator%2)
    return int(v)
bank=[[[[coeff(z) for z in row] for row in pair] for pair in t] for t in table]

def enumerate_words(tmp):
    c=P/"history_av_clock_second.c"
    (tmp/c.name).open("xb").write(c.read_bytes())
    (tmp/"bank.bin").open("xb").write(table.tobytes())
    subprocess.run(["/usr/bin/cc","-std=c11","-O3","-fno-fast-math","-ffp-contract=off","-msse4.1",
                   c.name,"-lm","-o","repeat"],cwd=tmp,check=True)
    out=subprocess.check_output(["./repeat"],cwd=tmp)
    pairs=[list(map(int,row.split())) for row in out.decode().splitlines()]
    check(len(pairs)==21 and all(n==(3**t-1)//2 for t,(n,h) in enumerate(pairs,1)))
    b=(tmp/"edge.bin").read_bytes()
    check(len(b)==8*sum(h for n,h in pairs))
    info=dict(header=sha(table.tobytes()),source=sha(c.read_bytes()),edge_file=sha(b),counts=pairs)
    return info

def exact(word):
    # Compute one lane as a polynomial of the sign scale. Also advance both full lanes as raw integers.
    clock_values=[]
    for cell in range(2):
        a=z=[1,1]
        p=b=[1]+[0]*9
        scale=2
        for v in word:
            tab=bank[1+v][cell]
            r,g,h,d,c=tab
            z=[r[i]*z[i]+g[i]*a[i]+h[i]*scale for i in (0,1)]
            a=[d[i]*a[i]+c[i]*scale for i in (0,1)]
            dc=(d[0]+d[1])//2
            dd=(d[0]-d[1])//2
            gc=(g[0]+g[1])//2
            gd=(g[0]-g[1])//2
            check(r[0]==r[1])
            before=[0]+p[:-1]
            b=[r[0]*u+gc*x+gd*y for u,x,y in zip(b,p,before)]
            b[0]+=(h[0]+h[1])*(scale//2)
            b[1]+=(h[0]-h[1])*(scale//2)
            p=[dc*x+dd*y for x,y in zip(p,before)]
            p[0]+=(c[0]+c[1])*(scale//2)
            p[1]+=(c[0]-c[1])*(scale//2)
            scale*=D
        clock_values.append((a[0]-a[1],z[0]-z[1],sum(p[1::2]),sum(b[1::2])))
    (f,_,pf,_),(s,t,ps,pt)=clock_values
    whole=F(-8*f-6*s-3*t,2*scale)
    ninth=F(-8*pf-6*ps-3*pt,scale)
    return whole,ninth

def quant(x):return min(16384,max(-16384,round(4096*x)))

def validate(tmp,info,lib):
    raw=(tmp/"edge.bin").read_bytes()
    check(sha(raw)==info["edge_file"])
    seen=set()
    model=event["Native"](lib)
    maxerr=max9=F(0)
    for key, in struct.iter_unpack("<Q",raw):
        n=key>>48
        row=key&((1<<48)-1)
        check(row>>(2*n)==0 and 1<=n<=21 and key not in seen)
        seen.add(key)
        seq=[(0,-1,1)[(row>>(2*i))&3] for i in range(n)]
        check(next(z for z in seq if z)==-1)
        whole,nine=exact(seq)
        max9=max(max9,abs(whole-nine))
        for sign in (1,-1):
            actual=F(list(model.sequence([sign*a for a in seq]))[-1][3])
            maxerr=max(maxerr,abs(actual-sign*whole))
            check(quant(actual)==sign*quant(nine)==sign*quant(whole))
        if len(seen)%1024==0:print("checked",len(seen),flush=True)
    check(maxerr<F(1501,10**16) and max9<F(21706,10**15))
    check(4096*(F(21706,10**15)+2*F(1501,10**16))<F(1,2**21))
    return dict(sweep=info,unique_cases=len(seen),native=model.receipt(),max_native_error=float(maxerr),
        max_ninth_error=float(max9),all_equal=True,orientation="first nonzero negative, both signs verified on fringe")

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder)
        info=enumerate_words(tmp)
        event["model"].emit(Path(sys.argv[2]),validate(tmp,info,Path(sys.argv[1])))
