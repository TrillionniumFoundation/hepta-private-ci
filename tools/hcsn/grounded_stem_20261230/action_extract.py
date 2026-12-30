"""Extract a single-event ACT circuit from verified physical matrices. No corpus input."""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import zlib

import numpy as np

from . import physical_actions as a
from .scale_replay import flow,require
from .scale_visit import SCALES

HERE=Path(__file__).resolve().parent
SIZE=32*32+a.J*(32+2)+1
PROFILE="hepta.research.act-isometry-single-event.v1"


def extract(w,heads,c):
    j=a.J
    proj=w["input_projection.weight"].astype("<f8")
    require(np.isfinite(proj).all() and not np.any(proj[-j:]),"projection leaks")
    require(not np.any(w["input_projection.bias"]),"init bias")
    require(np.array_equal(heads,np.eye(c.width)[-j:]),"head coupling")
    for k in ("time","gate"):
        require(not np.any(w["blocks.0."+k+".weight"][:j]),"dynamic "+k)
        require(not np.any(w["blocks.0."+k+".bias"][:j]),"nonzero "+k)
    rows=w["blocks.0.out.weight"][-j:]
    factors=np.diag(rows[:,:j]).astype("<f8")
    require(np.array_equal(rows[:,:j],np.diag(factors)) and not np.any(rows[:,j:]),"other neurons")
    for layer in range(c.layers):
        prefix="blocks.%d.out."%layer
        if layer:
            require(not np.any(w[prefix+"weight"][-j:]),"later layer interference")
        require(not np.any(w[prefix+"bias"][-j:]),"layer bias")
    require(w["heads.ACT.bias"][0]==0,"head bias")
    gram=proj.T@proj/c.width
    drivers=w["blocks.0.drive.weight"][:j].astype("<f8")@proj
    biases=w["blocks.0.drive.bias"][:j].astype("<f8")
    gains=3*c.effective_residual_scale*factors
    params=np.concatenate((gram.ravel(),drivers.ravel(),biases,gains,[c.rms_eps])).astype("<f8")
    require(len(params)==SIZE and np.isfinite(params).all(),"invalid field")
    return params


class Compact:
    def __init__(self,params):
        require(params.shape==(SIZE,) and params.dtype==np.dtype("<f8") and
                np.isfinite(params).all(),"wrong payload")
        z=params.copy()
        z.flags.writeable=False
        self.gram=z[:1024].reshape(32,32)
        end=1024+a.J*32
        self.drivers=z[1024:end].reshape(a.J,32)
        self.bias=z[end:end+a.J]
        self.gain=z[end+a.J:-1]
        self.eps=z[-1]
        require(self.eps>0 and np.allclose(self.gram,self.gram.T,rtol=0,atol=1e-13)
                and np.linalg.eigvalsh(self.gram)[0]>0,"bad norm")
    def predict(self,role,rows):
        i=a.ROLES.index(role)
        events=np.stack([a.event(role,f) for f in rows]).astype("<f8")
        rms=np.sqrt(((events@self.gram)*events).sum(1)+self.eps)
        u=(events@self.drivers[i])/rms+self.bias[i]
        q=u.reshape(-1,1,1)
        b=flow(q,np.zeros_like(q)).ravel()
        y=(b-.375)*self.gain[i]
        return a.decode(y)


def materialize(weights):
    manifest=json.loads((HERE/"scale_results.json").read_bytes())
    seen=json.loads((HERE/"physical_ui_results.json").read_bytes())["scales"]
    data={}
    for scale in SCALES:
        w,heads,c,record=a.build(weights,manifest,scale)
        require(record["template_sha256"]==seen[scale]["template_sha256"] and
                record["act0_f32_sha256"]==seen[scale]["act0_f32_sha256"],"parent version")
        params=extract(w,heads,c)
        raw=params.tobytes()
        data[scale]=dict(trunk=record["template_sha256"],heads=record["act0_f32_sha256"],
                         dtype="<f8",scalars=SIZE,bytes=len(raw),sha256=sha256(raw).hexdigest(),
                         packed=base64.b64encode(zlib.compress(raw,level=9)).decode())
        del w
    return dict(profile=PROFILE,roles=a.ROLES,fields=data)


def open_model(scale,path=None,proof=None):
    if path is None:
        path=HERE/"action_fields.json"
    if proof is None:
        proof=HERE/"action_fields.sha256"
    expected=proof.read_text().split()[0]
    data=path.read_bytes()
    require(sha256(data).hexdigest()==expected,"field manifest identity")
    obj=json.loads(data)
    require(obj["profile"]==PROFILE and tuple(obj["roles"])==a.ROLES,"profile")
    row=obj["fields"][scale]
    source=json.loads((HERE/"physical_ui_results.json").read_bytes())["scales"][scale]
    require(row["trunk"]==source["template_sha256"] and row["heads"]==source["act0_f32_sha256"],
            "wrong deployment")
    raw=zlib.decompress(base64.b64decode(row["packed"],validate=True))
    require(len(raw)==row["bytes"]==SIZE*8 and sha256(raw).hexdigest()==row["sha256"],"field")
    return Compact(np.frombuffer(raw,dtype="<f8"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("weights",type=Path)
    args=p.parse_args()
    print(json.dumps(materialize(args.weights),indent=2,sort_keys=True,allow_nan=False))
