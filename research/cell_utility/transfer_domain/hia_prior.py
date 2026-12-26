"""Audit nonzero-parent edits and distinguish arithmetic from identity and quality."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from hia_check import KERNEL, check
from prefix import Q, encoded, root
from .adapt import HERE, LEVELS, blocks, group


def rounding_box(residues, gram):
    bounds = [sum(abs(int(v)) for v in row)+4 for row in gram]
    if len(residues) != 2*len(bounds):
        raise ValueError("incomplete coordinates")
    return all(2*abs(v) <= Q**2 * b for v,b in zip(residues,bounds*2,strict=True))


def cases(folder, fit, source, probe):
    data = group(folder)
    zero = [[0]*65 for _ in range(2)]
    for n in LEVELS:
        table = sum(blocks(data[k]) for k in fit["keys"][:n])
        meta = json.loads((HERE/"adapt_freeze.json").read_bytes())["checkpoints"][str(n)]
        check(root(table.tolist()) == meta["blocks"],"changed observations")
        w = fit["models"][str(n)]
        for role, t in enumerate([table.sum(axis=0),*table]):
            weights = w["centered"][0] if role == 0 else w["centered_split"][role-1]
            prior = source["pooled"][0] if role == 0 else source["routed"][role-1]
            g,y = t[:,:65],t[:,65:].T
            tag = str(n)+"-"+("pool","user","tool")[role]
            def pack(label, candidate, parent):
                v = probe.make_case(tag+"-"+label, (g*Q**2).tolist(),(y*Q**2).tolist(),
                                    candidate,parent,4*Q,"frozen local edit")
                v.update(variant=label,bound=rounding_box(v["residues"],g),
                         match=root(parent) == root(prior))
                return v
            valid = pack("original",weights,prior)
            check(valid["bound"] and valid["match"], "quantization box")
            yield valid
            # Parent replaced but original residual copied.
            alternate = pack("zero_parent_recomputed",weights,zero)
            cut = len(valid["residues"]) * 16
            yield dict(alternate,variant="stale_claim",name=tag+"-stale", expected_status=103,
                       wire=alternate["wire"][:-cut]+valid["wire"][-cut:])
            # Consistent claim either with wrong parent or unchanged model.
            yield alternate
            yield pack("no_edit", prior, prior)


def run(folder, edits, source, chain, hepta, compiler):
    location = chain / "qualification/trajectory-useful-learning"
    sys.path.insert(0,str(location.resolve()))
    import hia_residual_probe as loader
    import hia_full_residual_probe as probe
    kernel = (location / "head_residual_q72_d65.hepta").read_bytes()
    check(hashlib.sha256(kernel).hexdigest() == KERNEL,"kernel identity")
    _, cc, prov = loader.pinned_source(chain,hepta.resolve(),compiler)
    fitted, src = json.loads(edits.read_bytes()),json.loads(source.read_bytes())
    proof = json.loads((HERE/"adapt_freeze.json").read_bytes())
    check(root(fitted) == proof["payload"] and root(src) == proof["prior"],"model version")
    items = list(cases(folder,fitted,src,probe))
    with tempfile.TemporaryDirectory() as tmp:
        lib, build = loader.build_kernel(kernel,cc,Path(tmp))
        request = dict(library=str(lib),artifact_sha256=build["artifact_sha256"],cases=[
            dict(name=c["name"],wire_hex=c["wire"].hex(),output_capacity=c["output_capacity"],
                 scratch_capacity=c["scratch_capacity"],coordinate_count=len(c["residues"])) for c in items])
        p = subprocess.run([sys.executable,"-I","-S","-B",str(Path(probe.__file__)),"--native-worker"],
                           input=encoded(request),capture_output=True,check=True,timeout=60)
        reply = json.loads(p.stdout)
        check(not p.stderr and not reply["hepta_modules_loaded"] and
              reply["artifact_sha256"] == build["artifact_sha256"],"worker mismatch")
    log = []
    for c,r in zip(items,reply["cases"],strict=True):
        check(r["name"] == c["name"] and r["abi_status"] == 0
              and r["status"] == c["expected_status"],"wrong status")
        expected = probe.pack128(c["residues"]) if not r["status"] else b""
        check(bytes.fromhex(r["output_hex"]) == expected.ljust(c["output_capacity"],b"\xa5"),
              "wrong coordinates or output mutation")
        item = dict(tag=c["name"],variant=c["variant"],status=r["status"],parent=c["match"],
                    residual_box=c["bound"] if not r["status"] else None,wire=probe.digest(c["wire"]))
        if not r["status"]:
            item["gap_upper_numerator"] = str(sum(v*v for v in c["residues"]))
        log.append(item)
    return dict(kernel=KERNEL,compiler=prov["compiler_sha256"],artifact=build["artifact_sha256"],
                gap_upper_denominator=str(4*Q**6),cases=log)


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
