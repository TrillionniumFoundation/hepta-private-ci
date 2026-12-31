"""Project the actual layer output matrix by the frozen two-event HCSN source response."""
from pathlib import Path
import hashlib,json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from quantity_math.field import image,SIZE,need

SLOTS={
    "parent":("d15bce666869bfaa67ef034570ccde061e5f778852375d84229518c217d40667",
              "38dec85f431f260b3a01d4dd6c02132d19c30998bf8646c25e09dc024be69a50"),
    "linked":("d2034c227222f33acfae4932cd653d5d2a4a29efb6760d024ad9417620636943",
              "143d69eb1e8c9a148bf3432d9dd0cb90624ee83b6e4082ce876fdf35a724780f"),
}
OFFSET=68488
SLOT_SHA="216c55e2876a1734de836a911362346b894efdd880199f7495fb4188cbc49c57"
def sha(b):return hashlib.sha256(b).hexdigest()

def read(w):
    sys.path.insert(0,str(w/"np"))
    import numpy as np
    from joint_portable.kernels import load
    from joint_scale.geometry import Layout
    layout=Layout("10")
    m,_,q,inv,c=load("10")
    need(np.max(abs(layout.U@inv-np.eye(20)))<1.e-10)
    results={}
    fields={}
    for key,(matrix,pin) in SLOTS.items():
        target=w/"signal"/key
        raw=(target/"math34.f32").read_bytes()
        need(sha(raw)==matrix)
        a=np.frombuffer(raw,"<f4").reshape(2560,2560)
        encoded=(a.T.astype("f8")@q[:,32:60]).reshape(20,-1)
        score=(layout.U@encoded/layout.scale).reshape(-1)
        bits=(score>0).astype("u1")
        need(sha(bits.tobytes())==pin and bits.tobytes()==(target/"math34.u8").read_bytes())
        slot=np.packbits(bits[OFFSET:OFFSET+8*SIZE],bitorder="little").tobytes()
        need(sha(slot)==SLOT_SHA and slot==(target/"math.bin").read_bytes()==image())
        fields[key]=slot
        results[key]=dict(matrix=matrix,readout=pin,total=len(bits),page=sha(slot),bits=8*SIZE,
                          wrong=0,minimum_absolute=float(abs(score).min()),worst_error=float(abs(abs(score)-1).max()))
    return fields,dict(offset=OFFSET,columns=28,source_rank=int(np.linalg.matrix_rank(layout.U)),
                       basis=m["basis"],slots=results,all_layers_swept=False)

if __name__=="__main__":
    print(json.dumps(read(Path(sys.argv[1]).resolve())[1],sort_keys=True,indent=2))
