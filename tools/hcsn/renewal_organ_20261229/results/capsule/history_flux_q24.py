from pathlib import Path
import json,hashlib,math,base64,zlib,io,gzip,zipfile
from fractions import Fraction as F
def check(b,msg="verification"):
    if not b:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
Q=1<<24
B=1<<59
def extract(root,cache):
    prev=root/"history_flux_bound.json"
    code=root/"history_flux_bound.py"
    check(sha(prev.read_bytes())=="4d114a358308b1b391ea3c457151df3c66cc454e187704b3b9b59f4252dd15bb")
    check(sha(code.read_bytes())=="1416c20d5a8ba8eb915021b00746dd35bba64e69d9c8db4d24a1fd937037ab17")
    r=json.loads(prev.read_bytes())
    item=next(v for v in r["refs"]if v[0]=="E22805")
    b=(cache/item[1]).read_bytes()
    check(len(b)==item[2]and sha(b)==item[3]and hashlib.sha1(b"blob %d\0"%len(b)+b).hexdigest()==item[1])
    q=json.loads(gzip.decompress(b));blob=base64.b64decode(q["files"]["arrays.npz"],validate=True)
    check(sha(blob)==q["sha256"]["arrays.npz"])
    import numpy as np
    from numpy.lib.format import read_magic,read_array_header_1_0
    values=[]
    with zipfile.ZipFile(io.BytesIO(blob))as archive:
        for name in ("log_weights","slopes","features"):
            key="fine_"+name+".npy"
            check(archive.getinfo(key).file_size<65536)
            f=io.BytesIO(archive.read(key))
            check(read_magic(f)==(1,0))
            shape,order,t=read_array_header_1_0(f,max_header_size=4096)
            check(not t.hasobject and t.str=="<f8")
            values.append(np.frombuffer(f.read(),t).reshape(shape,order="F"if order else "C").tolist())
    payload=json.loads(next(line[7:]for line in code.read_text().splitlines()if line.startswith("EDITED=")))
    selected=payload["adaptive96"]["weights"]
    a,s,features=values
    check(len(a)==len(s)==len(features)==257 and len(selected)==96)
    check(len(set(i for i,r in selected))==96)
    check(min(w for i,w in selected)>.29 and max(w for i,w in selected)<11)
    check(sum(F(w)for i,w in selected)<234)
    rows=[]
    for i,w in selected:
        check(-150<=a[i]<=0 and 0<=s[i]<=1 and all(0<=v<=1 for v in features[i]))
        rows.append([round(a[i]*(1<<48)),round(s[i]*B),round(w*B)]+[round(v*B)for v in features[i]])
    return rows,values,r["flux"]["models"]["adaptive96"]["certificate"]

def header(rows):
    data=",\n".join("    {"+",".join(str(x)+"LL"for x in row)+"}"for row in rows)
    return ("#pragma once\n#include <cstdint>\nnamespace hcsn_flux96 {\n"
        "inline constexpr std::int64_t atoms[96][6]={\n"+data+"\n};\n}\n").encode()

def exact_radius(cert):
    # Validate the discarded exponent tail using a finite positive rational sum.
    check(sum(F(64**k,math.factorial(k))for k in range(181))>2**90)
    check(cert["degree"]==32 and cert["intervals"]==[18,73])
    half_unit=F(1,2*Q)
    log_error=F(1,2**49)+F(10000,2*B)
    exp_error=2*log_error+F(64,B)+64*(F(30,B)+F(1,math.factorial(21)))+F(63,B)+F(1,2**90)
    mass_error=234*exp_error+96*F(3,2*B)
    moment_error=2*mass_error/F(29,100)+F(3,B)
    exact_input=[F(cert["max_value"],cert["scale"])+moment_error+half_unit,
        F(cert["max_derivative"],cert["scale"])+3*moment_error+F(1,B)+half_unit]
    arbitrary_input=[n+half_unit/4 for n in exact_input]
    check(all(n*Q<F(63,100)for n in arbitrary_input))
    def up(v):
        return (v.numerator*10**18+v.denominator-1)//v.denominator
    return dict(scale=10**18,max_exp_error=up(exp_error),mass_error=up(mass_error),
        normalized_moment_error=up(moment_error),exact_q24_input=list(map(up,exact_input)),
        continuous_input=list(map(up,arbitrary_input)),continuous_input_q24_units=[up(t*Q)for t in arbitrary_input])
def ref(rows,u):
    if abs(u)>Q*10000:return [0]*7
    logits=[row[0]*(1<<35)-row[1]*u for row in rows]
    top=max(logits)
    total=0
    S=0
    m=[0]*3
    p=[0]*3
    for x,row in zip(logits,rows):
        d=top-x
        if d>=64*Q*B:continue
        z=d//(64*Q)
        t=v=B
        for j in range(1,21):
            t=t*z//(B*j)
            v+=(-1 if j&1 else 1)*t
        check(0<=v<=B)
        for j in range(6):v=v*v//B
        w=v*row[2]//B
        total+=w
        S+=w*row[1]
        for j in range(3):
            m[j]+=w*row[j+3]
            p[j]+=w*(row[j+3]*row[1]//B)
    check(0<total<235*B and max([S]+m+p)<2**127)
    r=[x//total for x in m]
    z=S//total
    g=[x*z//B-y//total for x,y in zip(r,p)]
    return [1]+[round(F(k*Q,B))for k in r+g]
def grid():
    from random import Random
    rng=Random(257096)
    inner=[0,Q,-Q,-150*Q-Q//2,64*Q,-64*Q,10000*Q,-10000*Q]
    for n in range(1025):
        inner.append(-10000*Q+(20000*Q*n)//1024)
    for _ in range(768):
        inner.append(rng.randrange(-10000*Q,10000*Q+1))
    for _ in range(256):
        inner.append(rng.randrange(-400*Q,400*Q+1))
    edges=[-(1<<63),(1<<63)-1,-10000*Q-1,10000*Q+1]
    return sorted(set(inner+edges))
def diagnostic(values,x,w):
    a,s,v=values
    z=[p-x*t for p,t in zip(a,s)]
    pivot=max(z)
    e=[math.exp(q-pivot)for q in z]
    total=math.fsum(e)
    m=math.fsum(b*t for b,t in zip(e,s))/total
    out=[]
    for col in zip(*v):
        val=math.fsum(t*f for t,f in zip(e,col))/total
        grad=math.fsum(t*f*(m-l)for t,f,l in zip(e,col,s))/total
        out.append((val,grad))
    return max(abs(y-r/Q)for y,r in zip([p[0]for p in out]+[p[1]for p in out],w))
def run():
    import argparse,subprocess
    ap=argparse.ArgumentParser()
    ap.add_argument("cache",type=Path)
    ap.add_argument("binary",type=Path)
    u=ap.parse_args()
    root=Path(__file__).resolve().parent
    rows,values,cert=extract(root,u.cache)
    packed=header(rows)
    check((root/"history_flux_q24.hpp").read_bytes()==packed)
    bounds=exact_radius(cert)
    xs=grid()
    result=subprocess.run([str(u.binary.resolve())],input=("".join(str(k)+"\n"for k in xs)).encode(),
        capture_output=True,timeout=60,check=True)
    answers=[list(map(int,z.split()))for z in result.stdout.splitlines()]
    check(len(xs)==len(answers))
    count=0
    peak=0.
    for point,reply in zip(xs,answers):
        check(reply==ref(rows,point),"integer mismatch")
        if reply[0]:
            count+=1
            peak=max(peak,diagnostic(values,point/Q,reply[1:]))
    check(peak*Q<.51 and len(xs)-count==4)
    report=dict(rows=len(rows),input_Q=Q,internal_unit=B,domain=[-10000,10000],coeff_bytes=len(rows)*6*8,
                bounds=bounds,matched_in_domain=count,matched_rejections=len(xs)-count,matched_scalar_outputs=count*6,
                diagnostic_below_0_51_q24=True,response_sha256=sha(result.stdout),
                code_sha256=sha((root/"history_flux_q24.cpp").read_bytes()),coeff_sha256=sha(packed),
                prior_sha256=sha((root/"history_flux_bound.json").read_bytes()))
    print(json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False))
if __name__=="__main__":run()
