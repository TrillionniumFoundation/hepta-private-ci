"""Feed captured Cell ABI frames through the compiled HIA export without conversion."""
from itertools import product
from pathlib import Path
import json
import struct
import tempfile

from .native import Controller, need, pack, unpack, reference, F, T, sha, trunc


def verify(ctrl,data,sizes,steps):
    rows=[json.loads(v) for v in data.splitlines()]
    expected=list(product(sizes,(1,2),range(2,steps+1),(1,2),range(8)))
    need(len(expected)==len(rows),"incomplete capture")
    stats={}
    state={}
    projected={}
    for key,row in zip(expected,rows):
        size,g,i,p,l=key
        need(tuple(row[k] for k in ("size","generation","index","partition","lane"))==key,"order or identity")
        src=bytes.fromhex(row["input_hex"])
        dst=bytes.fromhex(row["output_hex"])
        need(len(src)==40 and len(dst)==24,"width")
        x=int.from_bytes(src[:16],"big",signed=True)
        d,t,e=struct.unpack(">qQQ",src[16:])
        y,z=unpack(dst)
        need((t,e)==((T if p==1 else 30001),1000),"test clock")
        ident=(size,g,p,l)
        if i==2:
            need(ident not in state and x%F==0,"bad initialization")
            projected[ident]=x
        else:
            need(state[ident]==x,"missing prior full state")
        need((y,z)==reference(x,d,t,e),"arithmetic")
        need(ctrl.bytes(src)==(0,dst),"direct byte mismatch")
        state[ident]=y
        once=ctrl.checked(trunc(x,F)*F,d,t,e)
        projected[ident],read=ctrl.checked(trunc(projected[ident],F)*F,d,t,e)
        entry=stats.setdefault(size+("/Memory" if p==1 else "/Prediction"),
                               dict(checked=0,nonzero_prior_low=0,nonzero_result_low=0,
                                    one_state_changes=0,one_projection_changes=0,
                                    chained_projection_changes=0,peak_projection_units=0))
        entry["checked"]+=1
        entry["nonzero_prior_low"]+=x%F!=0
        entry["nonzero_result_low"]+=y%F!=0
        entry["one_state_changes"]+=once[0]!=y
        entry["one_projection_changes"]+=once[1]!=z
        entry["chained_projection_changes"]+=read!=z
        entry["peak_projection_units"]=max(entry["peak_projection_units"],abs(read-z))
    return dict(file_sha256=sha(data),lanes=len(rows),matched=len(rows),profiles=stats)


def run(root):
    with tempfile.TemporaryDirectory() as td:
        ctrl=Controller(td)
        return dict(build=ctrl.data,short=verify(ctrl,(root/"ABI.jsonl").read_bytes(),("0.1B","0.5B","1B"),2),
                    long=verify(ctrl,(root/"LONG_ABI.jsonl").read_bytes(),("0.1B",),16),
                    deployment=False)


if __name__=="__main__":
    import sys
    root=Path(__file__).resolve().parents[3]/"research/hcsn_int01_v2_20261229"
    print(json.dumps(run(Path(sys.argv[1]) if len(sys.argv)>1 else root),indent=2))
