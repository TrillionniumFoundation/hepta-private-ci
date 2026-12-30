"""Isolated 0.1B numerical transport. This process receives only 5-bit symbols."""
from pathlib import Path
from hashlib import sha256
import sys, json, warnings
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import role_fast as fast

def through(kit,frames):
    check=fast.check
    check(sha256((kit/'SHA256SUMS').read_bytes()).hexdigest()==
          'ed45e85a9ab46f6730d3ea78fb9fbdc45b92ef3eadd98684a51dd6bdbe0831e4','pinned package')
    sys.path.insert(0,str(kit.resolve()))
    import role_stream as roles
    import edge_precision as ep
    roles.verify()
    check(1<=len(frames)<=2048 and all(len(x)==56 and all(type(k)==int and k in range(32) for k in x)
                                         for x in frames),'symbols')
    warnings.simplefilter('error',RuntimeWarning)
    e=roles.cell.h.CarryNative()
    audit={"exact_gemm_calls":0,"integer_fallbacks":0}
    reports=[]
    out=[]
    with fast.build() as kernel:
        controls=fast.trial(kernel,2)
        exact=fast.optimized(kernel,2,8192)
        for start in range(0,len(frames),96):
            batch=frames[start:start+96]
            with exact(ep,audit):
                restored,detail=roles.transfer(e,batch)
            check(restored==batch and detail["resumed"]==len(batch),"state")
            if start==0:
                raw,_=roles.transfer(e,batch[:2])
                check(raw==restored[:2],"integer parity")
            reports.append(detail)
            out.extend(restored)
    info=dict(controls=controls,audit=audit,calls=e.calls,frames=len(out),
              compared=sum(x["comparisons"] for x in reports),
              resumed=sum(x["resumed"] for x in reports),symbols=sum(x["symbols"] for x in reports),
              state=sha256(b''.join(bytes.fromhex(x["trajectory"]) for x in reports)).hexdigest())
    return dict(out=out,report=info)


if __name__=="__main__":
    print(json.dumps(through(Path(sys.argv[1]),json.load(sys.stdin)),separators=(',',':')))
