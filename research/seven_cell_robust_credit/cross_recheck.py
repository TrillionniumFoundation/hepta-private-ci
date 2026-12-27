"""Replay the two hardware reports, the cluster contrasts and the solver witnesses."""
import base64
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import zlib

import numpy as np

from cross_inputs import HERE, SPECS, check, sha, freeze
from cross_score import compare
from plant_exact import run


def read(name):
    return json.loads((HERE/name).read_bytes())


def recheck():
    check(freeze()==read("cross_freeze.json"))
    for k,v in read("cross_lock.json")["files"].items():
        check(sha((HERE/k).read_bytes())==v)
    blocks = read("cross_blocks.json")
    x,y = read("cross_rog.json"),read("cross_pocket.json")
    check(x["blocks_sha256"]==y["blocks_sha256"]==sha((HERE/"cross_blocks.json").read_bytes()))
    check(len(blocks)==8 and set(blocks)==set(x["receipts"])==set(y["receipts"]))
    z = np.asarray(blocks["split"])
    check(z.shape==(64,4))
    for key,v in blocks.items():
        check(x["receipts"][key]["trace"]==y["receipts"][key]["trace"])
        diff = np.asarray(v)-z
        for r in (x,y):
            check(np.allclose(np.mean(v,axis=0),r["by_family"][key],rtol=0,atol=1e-14))
            check(math.isclose(np.mean(v),r["all_terms"][key][0],rel_tol=0,abs_tol=1e-13))
            if key!="split":
                check(compare(diff.mean(axis=1))==r["paired"][key])
            if key=="zero":
                for j,name in enumerate(SPECS):
                    check(compare(diff[:,j],True)==r["family_zero"][name])
            check(r["gate"] and all(v["passed"] for v in [*r["paired"].values(),*r["family_zero"].values()]))
    raw = zlib.decompress(base64.b64decode((HERE/"plant_witness.z.b64").read_bytes().strip(),validate=True))
    receipt = read("plant_receipt.json")
    check(receipt["run_source"]==receipt["source"]==sha((HERE/"plant_dual.py").read_bytes()))
    check(receipt["submissions"]==1 and receipt["stopped"] and receipt["release"]=="released")
    check(not receipt["missing"] and receipt["outcome"]["compute_succeeded"])
    with TemporaryDirectory() as d:
        folder = Path(d)
        (folder/"plant_device.json").write_bytes((HERE/"plant_device.json").read_bytes())
        (folder/"plant_witness.bin").write_bytes(raw)
        for f in receipt["artifacts"]:
            part = (folder/f["name"]).read_bytes()
            check((len(part),sha(part))==(f["bytes"],f["sha256"]))
        check(run(folder)==read("plant_exact.json"))
    print("8 arms, 64 blocks, 128 pairs, both information sets verified")


if __name__=="__main__":
    recheck()
