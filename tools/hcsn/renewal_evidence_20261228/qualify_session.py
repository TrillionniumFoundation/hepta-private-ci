"""Real ordered edit, reuse, and rollback across a 24-event stream per size."""
import argparse
import json
from pathlib import Path

import numpy as np

from .codec import digest
from .session import Cell
from .runtime import Reader, linear
from .transfer import contexts, check


def run(root, patches, size, out):
    source = "synthetic-662288-0"
    body = contexts()[2][0,:24,:16]
    encoded = contexts()[2][0:1,:24]
    patch = patches / size / "sequential.npz"
    pin = digest(patch)
    with Reader(root/size) as m:
        expected = json.loads((patches/size/"report.json").read_bytes())["parent"]
        cell = Cell(m,expected,source)
        h, baseline, _ = m.forward(encoded)
        first = cell.run(body[:6],source,0,0)
        cell.adopt(0,patch,pin)
        stale_rejected = False
        try:
            cell.run(body[6:7],source,6,0)
        except ValueError:
            stale_rejected = True
        check(stale_rejected and cell.cursor==6, "stale generation")
        middle = cell.run(body[6:18],source,6,1)
        cell.adopt(1)
        last = cell.run(body[18:],source,18,2)
        expected_edited = {}
        with np.load(patch, allow_pickle=False) as p:
            for k in ("ACT","CTRL"):
                expected_edited[k] = linear(h[:,6:18],p[k],m.pair("heads."+k)[1])[0]
        def err(item, k):
            ref = baseline[k][0,item["start"]:item["next"]]
            return float(abs(np.asarray(item["signals"][k])-ref).max())
        post = max(err(last,k) for k in baseline)
        protected = max(err(middle,k) for k in baseline if k not in expected_edited)
        edited = max(float(abs(np.array(middle["signals"][k])-v).max()) for k,v in expected_edited.items())
        check(max(post,protected,edited,max(err(first,k) for k in baseline))<2e-5,"trace discrepancy")
        check(err(middle,"ACT")>.01, "ineffective edit")
        ref = np.where(body[:,12:16],baseline["ACT"][0],-np.inf)
        proposals = np.argmax(np.column_stack((np.zeros(len(ref)),ref)),axis=1)
        check(last["proposal"]==proposals[18:].tolist(),"rollback action mismatch")
        result = dict(size=size, source=source, parent=expected, patch=pin,
                      generations=[first["generation"],middle["generation"],last["generation"]],
                      positions=[first["next"],middle["next"],last["next"]], stale_rejected=stale_rejected,
                      protected_max=protected, edit_readback_max=edited, restored_max=post,
                      changed=int((proposals[6:18]!=middle["proposal"]).sum()),
                      act_change=err(middle,"ACT"))
        print(result,flush=True)
        (out/(size+".json")).write_text(json.dumps(result,indent=2)+"\n")
        (out/(size+"-request.json")).write_text(json.dumps(dict(manifest_sha256=expected,
                   source=source,events=body.tolist()),indent=2)+"\n")
        (out/(size+"-trace.json")).write_text(json.dumps([first,middle,last])+"\n")


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for name in ("models","patches","output"):
        p.add_argument(name,type=Path)
    p.add_argument("sizes",nargs="+")
    a = p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    for size in a.sizes:
        run(a.models,a.patches,size,a.output)
