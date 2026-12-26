"""Feed the exact third-round data to the pinned HRV1 compiler and native worker."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from compact import Q, RIDGE, D, development, identity, moments, q24, q48_bytes
from evaluate_compact import locked
from prefix import DOMAINS, require

PINS = {
    "hia_full_residual_probe.py": "0fc2a4392dee254cc04303696f0c9ff34976a75884be677a89eb35e767351a12",
    "hia_residual_probe.py": "000d1d9a6a5fccbd6d52677bc4f57b0cc8fdaec4822b303e8e4a970409c5ce27",
    "head_residual_q72_d65.hepta": "396db997536ab629f1def8faa6f788df72bcf55c0146180f6bb28e0e6a4e28f1",
}


def cases(root, weights, probe):
    register = locked()
    for d in DOMAINS:
        columns, train, _ = development(root,d)
        lock = register[d]
        require(identity(d,columns)==lock["manifest"],"feature mismatch")
        with np.load(weights/(d+".npz"),allow_pickle=False) as f:
            for name in ("prior","direct","online","head_adam"):
                if name == "prior":
                    part = train.subset(train.teacher < 2)
                    model = name
                else:
                    part = train
                    model = f"{name}_{lock['methods'][name]['selected']}_0"
                coef = f[model]
                require(sha256(coef.tobytes()).hexdigest()==lock["digest"][model],"model")
                c = moments(part.x,part.y,part.actions)
                w = q24(coef).T
                m = (c.astype(object) * (Q*Q)).tolist()
                good = probe.make_case(d+"_"+name, m[:D],m[D:],w.tolist(),[[0]*D]*part.actions,
                                       RIDGE*Q,"public prefix panel")
                raw = q48_bytes(c,part.actions)
                require(good["wire"][32:32+len(raw)]==raw, "Q48 ordering")
                # Residual in unscaled count units times Q. Use Python integers throughout.
                residual = (w.astype(object) @ (c[:D]+RIDGE*np.eye(D,dtype=np.int64))
                            - Q*c[D:].astype(object))
                require([v*Q**2 for v in residual.flat] == good["residues"],"Q72 arithmetic")
                ss = sum(int(v)**2 for v in residual.flat)
                good["gap_numerator"] = ss
                good["gap_denominator"] = RIDGE*Q**2
                good["rows"] = len(part.y)
                yield good
                for bad in probe.refusal_cases(good):
                    if bad["name"] in {"last-coordinate-claim-differs","cross-block-gram-term-differs",
                                      "scratch-one-byte-short"}:
                        bad["name"] = good["name"]+"_"+bad["name"]
                        yield bad


def run(root, weights, chain, upstream, bootstrap, checkout):
    for p,h in PINS.items():
        require(sha256((checkout/p).read_bytes()).hexdigest()==h, "probe pin")
    sys.path.insert(0,str(checkout))
    import hia_residual_probe as loader
    import hia_full_residual_probe as probe
    _, compiler, source = loader.pinned_source(chain,upstream,bootstrap/"native-compiler")
    info = json.loads((bootstrap/"bootstrap.json").read_bytes())
    require(info["compiler_sha256"]==sha256(compiler).hexdigest()
            and info["standalone_exec_fixed_point"] and info["status"]=="PASS","bootstrap")
    samples = list(cases(root,weights,probe))
    require(len(samples)==32,"missing cases")
    with TemporaryDirectory() as scratch:
        lib, build = loader.build_kernel((checkout/"head_residual_q72_d65.hepta").read_bytes(),
                                        compiler, Path(scratch))
        request = dict(library=str(lib),artifact_sha256=build["artifact_sha256"],cases=[
            dict(name=c["name"],wire_hex=c["wire"].hex(),output_capacity=c["output_capacity"],
                 scratch_capacity=c["scratch_capacity"],coordinate_count=len(c["residues"]))
            for c in samples])
        result = subprocess.run([sys.executable,"-I","-S","-B",str(checkout/"hia_full_residual_probe.py"),
                                  "--native-worker"],input=json.dumps(request).encode(),
                                 capture_output=True,check=True,timeout=45)
        received = json.loads(result.stdout)
        require(not result.stderr and not received["hepta_modules_loaded"]
                and received["artifact_sha256"] == build["artifact_sha256"],"worker")
    checks = []
    for c,out in zip(samples,received["cases"],strict=True):
        require(c["name"]==out["name"] and out["abi_status"]==0
                and c["expected_status"]==out["status"],"status")
        expected = probe.pack128(c["residues"]) if not out["status"] else b""
        actual = bytes.fromhex(out["output_hex"])
        require(actual==expected+b"\xa5"*(c["output_capacity"]-len(expected)), "output")
        require(out["input_and_guards_unchanged"] and out["scratch_suffix_unchanged"],"guard")
        checks.append(dict(name=c["name"],status=out["status"],words=len(expected)//16,
                     input_sha256=sha256(c["wire"]).hexdigest(),output_sha256=sha256(actual).hexdigest(),
                     **{k:c[k] for k in ("gap_numerator","gap_denominator","rows")
                        if k in c and not out["status"]}))
    return {"source":source, "probe":PINS,"build":build, "checks":checks,
            "accepted_words":sum(v["words"] for v in checks),
            "refusals":sum(v["status"]!=0 for v in checks)}


if __name__=="__main__":
    print(json.dumps(run(*(Path(arg).resolve() for arg in sys.argv[1:])),indent=2,sort_keys=True))
