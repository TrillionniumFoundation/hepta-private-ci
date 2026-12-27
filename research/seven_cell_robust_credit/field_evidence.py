"""Check field receipts and the independent upstream dense checkpoint manifests."""
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

from field_bound import certificates

HERE = Path(__file__).resolve().parent
REVISION = "48de20776b0e0cd863f6112b2c2295774f020d38"


def read(name):
    return json.loads((HERE/name).read_bytes())


def require(ok):
    if not ok:
        raise ValueError("field evidence mismatch")


def duo_limit(n):
    h = F(2,n-1)
    # |tanh''| <= 4/(3*sqrt(3)) < 4/5. Sigmoid second derivative <= 1/4.
    e = F(1,2**28)
    return (F(4,5)*F(8,5)**2*h*h/8 + 4*e, h*h/32 + 4*e)


def verify(root):
    c = read("field_receipt.json")
    require(c["release"]=="released" and c["stopped"] and not c["missing"] and c["submissions"]==1)
    require(c["source"]==c["run_source"]==sha256((HERE/"field_mesh.py").read_bytes()).hexdigest())
    require(c["outcome"]["compute_succeeded"] and c["request"]=="T4")
    data = (HERE/"field_device.json").read_bytes()
    require(c["artifact"]==dict(sha256=sha256(data).hexdigest(),size=len(data)))
    gpu = json.loads(data)
    require("T4" in gpu["gpu"] and gpu["peak_gpu_bytes"]>0)
    certs = certificates()
    require(certs == read("field_certificate.json"))
    simple, fast = read("field_native.json"),read("field_duo_native.json")
    manifests = read("field_mesh_pins.json")
    require(manifests["revision"]==REVISION)
    report = []
    for label,proof,a,b in zip(("0.1B","0.5B","1B"),certs,read("field_cpu.json"),gpu["rows"],strict=True):
        raw = (root/"research/hcsn_foundation_20261227/manifests"/(label+".json")).read_bytes()
        require(sha256(raw).hexdigest()==manifests["files"][label])
        md = json.loads(raw)
        require(md["metadata"]["label"]==label)
        require(md["metadata"]["grid"]==[a["n"]]*3+[a["m"]])
        tensors = md["tensors"][:7]
        require(len(tensors)==7 and [t["payload_sha256"] for t in tensors]==a["sha256"])
        require([t["owner"] for t in tensors]==list(range(7)))
        require(sum(t["numel"] for t in tensors)==proof["original"]==a["slots"]==b["slots"])
        require(a["table"]==b["table"]==proof["table"])
        require(len(a["errors"])==len(b["errors"])==7)
        delta = 0.
        for x,y in zip(a["errors"],b["errors"],strict=True):
            require(len(x)==len(y)==14 and all(0 <= v < 5e-7 for v in x+y))
            delta = max(delta,max(abs(v-w) for v,w in zip(x,y,strict=True)))
        require(delta < 1e-14)
        base,duo = simple["rows"][label],fast["rows"][label]
        require(base["fields"]==duo["fields"]==1694 and base["trajectories"]==duo["trajectories"]==56)
        require(base["steps"]==duo["steps"]==2688 and base["state_max"]==duo["state_max"])
        require(base["calls"]*3==duo["calls"]*13)
        msg,belief = duo_limit(a["n"])
        upper = max(msg,belief,F(proof["upper_billionths"]["gate"],10**9),
                    F(proof["upper_billionths"]["drive"],10**9),
                    F(proof["upper_billionths"]["continuation"],10**9))
        require(max(duo["fields_max"]) < upper < F(1,500))
        report.append(dict(label=label, slots=a["slots"],matched=7, max_difference=delta,
                           duo_upper_billionths=-(-upper*10**9//1)))
    return report


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),indent=2,sort_keys=True))
