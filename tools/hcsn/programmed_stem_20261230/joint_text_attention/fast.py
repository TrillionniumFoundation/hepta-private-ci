from pathlib import Path
import sys,json,hashlib,time
D=Path(__file__).resolve().parent
E=D.parent
W=E.parent/"work"
sys.path[:0]=[str(D),str(W/"np"),str(E/"joint_books"),str(E/"joint_story")]

import os,ctypes as C,subprocess,tempfile,statistics,base64
from books import np,require,sha,physical,block,direct,IDS,REF
from attention import read,expand
from bench import Engine,MODES,FLAGS
from table import build,sweep
from enclose import exact

class Compiler(Engine):
    def __init__(self,c):
        super().__init__(c,read())
        with tempfile.TemporaryDirectory(dir=W/"joint_text_attention") as tmp:
            path=Path(tmp)/"lut.so"
            subprocess.run(["cc",*FLAGS,str(D/"lookup.c"),"-o",str(path)],
                env={**os.environ,"TMPDIR":tmp},check=True)
            self.add=C.CDLL(str(path))
        fn=self.add.lookup
        fn.argtypes=[C.c_int]*3+[C.c_void_p]*2+[C.c_float]+[C.c_void_p]*3
        fn.restype=None
        self.fn=fn
        data,_=build(self.coef,12)
        require(data is not None and len(data)==4096)
        self.rom=np.frombuffer(data,"u1")
        require(exact(self.coef,0)["certified"])

    def run(self,mode,x,every):
        if mode in MODES:return self.call(mode,x,every)[:2]
        require(x.dtype==np.uint8 and x.ndim==2 and x.shape[1]==64 and x.flags.c_contiguous)
        require(0<len(x)<=65536 and mode in ("sty2_lut","ready_lut"))
        out=np.empty((len(x),64 if every else 1),"<u8")
        last=np.empty((len(x),8),"f4")
        args=(int(mode=="sty2_lut"),int(every),len(x),x.ctypes.data,self.coef.ctypes.data,
              float(len(self.rom)*4),self.rom.ctypes.data,out.ctypes.data,last.ctypes.data)
        t=time.perf_counter_ns()
        self.fn(*args)
        ns=time.perf_counter_ns()-t
        return out,ns

def main():
    sdk=Compiler(physical()[0])
    report=sweep(sdk.coef)
    for d,key in report.items():
        b=max(key["bins"])
        print(d,b,key["conflict"],flush=True)
    data=[]
    for name in IDS:
        x,y,n=block(name)
        data.append(x)
        keys=direct(x)
        require(sha(keys.tobytes())==REF["books"][name]["window"]["histories"])
        for mode in ("sty2_lut","ready_lut"):
            out,_=sdk.run(mode,x,True)
            require(np.array_equal(expand(out),keys))
            require(np.array_equal(sdk.run(mode,x,False)[0],out[:,-1:]))
    times={}
    x=np.concatenate(data,axis=0)
    modes=MODES+("sty2_lut","ready_lut")
    for every,tag in ((False,"terminal"),(True,"online")):
        ref=sdk.run("shift",x,every)[0]
        rows={m:[] for m in modes}
        for j in range(10):
            i=j%len(modes)
            for m in modes[i:]+modes[:i]:
                result,ns=sdk.run(m,x,every)
                require(np.array_equal(result,ref))
                if j:rows[m].append(ns)
        times[tag]=rows
        print(tag,{m:round(statistics.median(v)/x.size,2) for m,v in rows.items()})
    obj=dict(certificate=report,raw_ns=times,inputs=x.size,modes=modes,rows=len(x),
             rom=sha(sdk.rom.tobytes()))
    buf=(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()
    raw=base64.b64encode(sdk.rom.tobytes())+b"\n"
    if sys.argv[1:]==["--write"]:
        require(not (D/"REVIEW.sha256").exists())
        for name,content in (("LOOKUP.json",buf),("ROM.u8.base64",raw)):
            with (D/name).open("xb") as f:f.write(content)
    else:
        require(not sys.argv[1:])
        orig=json.loads((D/"LOOKUP.json").read_bytes())
        alt=json.loads(buf)
        del orig["raw_ns"],alt["raw_ns"]
        require(orig==alt and raw==(D/"ROM.u8.base64").read_bytes())
if __name__=="__main__":main()
