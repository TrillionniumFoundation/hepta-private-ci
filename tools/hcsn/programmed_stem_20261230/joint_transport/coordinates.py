"""Read actual physical source pages, bind versions, and reproduce the two-event map."""
from pathlib import Path
import sys,hashlib,json,importlib
D=Path(__file__).resolve().parent
E=D.parent

def require(x,msg="invariant"):
    if not x:raise ValueError(msg)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def inputs(work,upstream):
    # Only the two previously inspected modules from the specified revision are executed.
    spec=json.loads((D/"UPSTREAM.json").read_bytes())
    for file,ref in spec["files"].items():
        p=upstream/file
        require(p.is_file() and not p.is_symlink(),file)
        data=p.read_bytes()
        require(len(data)==ref["bytes"] and sha(data)==ref["sha256"],file)
    for row in (D/"DEPENDENCIES.sha256").read_text().splitlines():
        pin,path=row.split()
        require(sha((D/path).read_bytes())==pin,path)
    sys.path[:0]=[str(upstream),str(E),str(work/"np")]
    modules=[]
    for k in ("mergeable_readout","summary_transport"):
        obj=importlib.import_module(k)
        require(Path(obj.__file__).resolve()==upstream/(k+".py"),"module origin")
        modules.append(obj)
    return tuple(modules)

def name(**meta):
    return sha(json.dumps(meta,sort_keys=True,separators=(",",":")).encode())

# Logical field boundaries. The second voice field uses an earlier free interval.
SEGMENTS=[("legacy",0,25248),("voice_second",25248,32736),("symbol",35840,44336),
          ("temporal",44336,50336),("vision",50336,56296),("language",56296,60184),
          ("chain",60184,61464),("voice_first",61464,68488),("math",68488,70328),
          ("control",70328,70816)]
def responses(layout,lag):
    from stem import advance
    from joint_scale.geometry import sig
    x=layout.source@layout.drive.T/layout.rx
    dt=.05+.95*sig(layout.tb+layout.source@layout.time.T/layout.rx)
    b,a=layout.transition(x,dt)
    b,_=advance(0.*b,b,a,float(lag))
    return 6*(b-.375)

def physical(work):
    import numpy as np
    from joint_portable.kernels import load
    from joint_scale.geometry import Layout
    ten=json.loads((E/"joint_export/TEN.json").read_bytes())
    layout=Layout("10")
    meta,_,q,inv,_=load("10")
    require(np.array_equal(layout.U,responses(layout,.35)),"clock")
    require(np.max(np.abs(layout.U@inv-np.eye(20)))<1.e-10,"basis inverse")
    out={}
    arrays={}
    scores={}
    for k in ("parent","linked"):
        spec=ten["ten_"+k]
        p=work/"signal"/k
        b=(p/"source34.u8").read_bytes()
        require(sha(b)==spec["page"] and len(b)==71680 and set(b)=={0,1},"readout identity")
        bits=np.frombuffer(b,"u1")
        raw=(p/"source34.f32").read_bytes()
        require(sha(raw)==spec["matrix"],"matrix identity")
        matrix=np.frombuffer(raw,"<f4").reshape(2560,2560)
        coef=(matrix.T.astype("f8")@q[:,32:60]).reshape(20,-1)/layout.scale
        h=layout.U@coef
        require((h>0).astype("u1").tobytes()==b,"wrong physical sign")
        control=np.packbits(bits[70328:70816],bitorder="little").tobytes()
        require(sha(control)==spec["code"],"controller identity")
        free=np.ones(len(b),dtype=bool)
        for _,lo,hi in SEGMENTS:
            require(free[lo:hi].all(),"overlap")
            free[lo:hi]=False
        require((bits[free]==0).all(),"reserve")
        arrays[k]=(2*bits.astype("i8")-1).reshape(2560,28)
        scores[k]=coef
        out[k]=dict(page=spec["page"],matrix=spec["matrix"],source_basis=meta["basis"],
                    minimum_absolute_score=float(abs(h).min()),
                    max_signed_error=float(abs(h-arrays[k].reshape(h.shape)).max()),
                    mismatches=0,read_bits=len(b),free_zero_bits=int(free.sum()))
    compare=arrays["parent"].ravel()!=arrays["linked"].ravel()
    out["segments"]={label:[lo,hi,int(compare[lo:hi].sum())] for label,lo,hi in SEGMENTS}
    require(sum(int(z[2]>0) for z in out["segments"].values())==1 and
            out["segments"]["temporal"][2]==int(compare.sum())==116,"segment identity")
    return layout,arrays,scores,out
