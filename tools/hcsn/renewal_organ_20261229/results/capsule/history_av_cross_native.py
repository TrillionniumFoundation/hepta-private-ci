"""Verify the specialized clock over all binary-phase prefixes. No media."""
import ctypes as ct,runpy,json,tempfile,subprocess,time,statistics,os,sys
from pathlib import Path
os.environ.update(CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
import numpy as np
P=Path(__file__).resolve().parent
from hashlib import sha256
def sha(data):return sha256(data).hexdigest()
def need(x):
    if not x:raise ValueError("check HIA")
def read(path,h):
    need(path.is_file() and not path.is_symlink())
    b=path.read_bytes()
    need(sha(b)==h)
    return b
receipt=json.loads(read(P/"history_av_cross_hia.json","ea5f6420c6c3918546315e1520863df642cce08db2969596d822d762b3bce0d0"))
script=P/"history_av_cross_hia.py"
read(script,receipt["builder"])
kernel=runpy.run_path(str(script))
base=kernel["base"]
ref=kernel["ref"]
clock=ref["clock"]
old=json.loads(read(P/"history_av_clock_lower.json","349ead848fe0a2e656f128d4ff062b014babc41864cc4173d3d64f00b614bbf3"))
code=P/"history_av_cross_native.c"
read(code,"07262e11b3511bd3ac7d5a9bdf75593b5270f33927d9b13c92fdd9ba5e0dfaa3")
fields=kernel["receipt"]["summary"]
U,V,I=ct.c_uint64,ct.c_void_p,ct.c_uint
def prepare(a,b,root):
    read(a,receipt["artifact_sha256"])
    need(kernel["program"]()==read(P/"history_av_cross_32.hepta",receipt["source"]))
    new=ct.CDLL(str(a.resolve()))
    previous=base["load_kernel"](b,old)
    fns=[]
    for m in (new,previous):
        for name,count in base["ENTRY"].items():
            f=getattr(m,name)
            f.argtypes=[U]*count
            f.restype=U
            fns.append(ct.cast(f,V))
    ops=(V*len(fns))(*fns)
    path=root/"compare.so"
    flags=["/usr/bin/cc","-Wall","-Wextra","-Werror","-O3","-std=c11","-fPIC","-shared",code.name,"-o",path.name]
    (root/code.name).open("xb").write(code.read_bytes())
    subprocess.run(flags,cwd=root,check=True)
    driver=ct.CDLL(str(path))
    driver.all.argtypes=[V,V]
    driver.run.argtypes=[V,I,I,I,I,V,V]
    driver.invalid_example.argtypes=[V]
    driver.invalid_example.restype=U
    return (new,previous),driver,ops,dict(flags=flags,artifact=sha(path.read_bytes()),source=sha(code.read_bytes()))
def full(driver,ops):
    a=np.zeros((2,21,4),np.uint64)
    need(driver.all(ops,a.ctypes.data)==0)
    out=[]
    for j,rows in enumerate(a.tolist()):
        for t,(n,b,c,z) in enumerate(rows):
            need(n==(1<<(t+2+j)) and c==2*fields["lengths"][j*21+t] and z>=2)
        out.append(dict(lag=j+1,by_length=rows,total=[sum(v)for v in zip(*rows)]))
    need(sum(v["total"][1]for v in out)==2*fields["entries"])
    return dict(all_q12_equal=True,order=["prefixes","branch","corrections","zero"],counts=out)
def counterexample(driver,ops,modules):
    key=driver.invalid_example(ops)
    word=[]
    while key>1:
        key,s=divmod(key,3)
        word.append(s-1)
    need(key==1 and word)
    word.reverse()
    for lag in (1,2):
        bad=False
        for r in range(lag):
            signs=[k for k in word[r::lag] if k]
            bad|=any(a==b for a,b in zip(signs,signs[1:]))
        need(bad)
    outputs=[]
    for p,m in zip((32,49),modules):
        coeff=ref["coefficients"](p)
        a,b,c,d,e,f=[1<<(p-1)]*6
        for x,state in zip(word,ref["integer_run"](word,p,coeff)):
            i,j=x+1,1-x
            a,b,c,d,e,f=m.fast(i,a),m.fast(j,b),m.slow(i,c),m.slow(j,d),m.boundary(i,e,c),m.boundary(j,f,d)
            need(state==(a,b,c,d,e,f))
        q=m.q12(a,b,c,d,e,f)-16384
        outputs.append(dict(raw=ref["head"](state,p),native=q,bits=p))
    need(outputs[0]["native"]!=outputs[1]["native"]==outputs[1]["raw"])
    return dict(invalid_word=word,results=outputs)
def timing(driver,ops):
    groups=[]
    rng=np.random.default_rng(816321)
    for lag in (1,2):
        n,t=16384,21
        a=rng.integers(0,2,(n,t+lag),dtype=np.uint8)
        out=[np.empty((n,t),np.uint16)for _ in range(2)]
        calls=[(ct.byref(ops,4*i*ct.sizeof(V)),p,lag,n,t,a.ctypes.data,out[i].ctypes.data)for i,p in enumerate((32,49))]
        times=[]
        for j in range(14):
            row={}
            for k in ((0,1)if j%2==0 else (1,0)):
                w=time.perf_counter_ns()
                c=time.process_time_ns()
                result=driver.run(*calls[k])
                c=time.process_time_ns()-c
                w=time.perf_counter_ns()-w
                need(result==0)
                row[("p32","p49")[k]]=[c,w]
            need(np.array_equal(*out))
            if j>=2:times.append(row)
        speed={}
        for i,mode in enumerate(("cpu","wall")):
            rates={}
            for k in ("p32","p49"):
                values=[r[k][i]/(n*t)for r in times]
                rates[k]=[min(values),statistics.median(values),max(values)]
            rates["ratio_p49_over_p32"]=rates["p49"][1]/rates["p32"][1]
            speed[mode]=rates
        groups.append(dict(lag=lag,rows=n,steps=t,ns_per_step=speed,samples=times,
                           output=sha(out[0].astype("<u2").tobytes()),input=sha(a.tobytes())))
    return dict(seed=816321,warmup=2,measured=12,alternate=True,groups=groups)
def invalid(driver,ops):
    x=np.zeros(23,np.uint8)
    y=np.zeros(21,np.uint16)
    def trial(p=32,lag=2,n=1,t=21):
        return driver.run(ops,p,lag,n,t,x.ctypes.data,y.ctypes.data)
    n=0
    for j in range(23):
        for v in (2,255):
            x[j]=v
            need(trial()==-2)
            x[j]=0
            n+=1
    for args in [(31,),(32,0),(32,3),(32,1,0),(32,1,65537),(32,1,1,0),(32,1,1,22)]:
        need(trial(*args)==-1)
        n+=1
    return n
def main(a,b,out):
    with tempfile.TemporaryDirectory()as r:
        modules,driver,ops,config=prepare(a,b,Path(r))
        witness=counterexample(driver,ops,modules)
        print(witness,flush=True)
        checks=full(driver,ops)
        print([z["total"]for z in checks["counts"]],flush=True)
        reject=invalid(driver,ops)
        speeds=timing(driver,ops)
        print([g["ns_per_step"]for g in speeds["groups"]],flush=True)
        clock.emit(out,dict(p32=receipt["artifact_sha256"],p49=old["artifact_sha256"],driver=config,
                  verification=checks,invalid=witness,rejected=reject,timing=speeds,source=sha(Path(__file__).read_bytes())))
if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
