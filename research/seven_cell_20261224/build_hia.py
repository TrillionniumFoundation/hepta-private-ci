"""Build the scalar research kernels. Does not fetch or install dependencies."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REV = "62649f3b05e84ef1309837de52958ca6df8fb923"
MODULES = {"credit":"credit_step.hepta","pilot_filter":"pilot_filter.hepta",
           "pilot_value":"pilot_value.hepta","view_gate":"view_gate.hepta","split":"split_value.hepta","symmetric_location":"symmetric_location.hepta",
           **{n:"roles/"+n+".hepta" for n in
              ("vote_encoder","gain_memory","gain_predict","claim_read","vote_loss","serve_claim")}}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def build(compiler,destination):
    if subprocess.check_output(["git","-C",compiler,"rev-parse","HEAD"],text=True).strip()!=REV:
        raise ValueError(f"expected TrillionniumFoundation/Hepta at {REV}")
    destination.mkdir(exist_ok=False)
    linker=subprocess.check_output(["ld","--version"],text=True).splitlines()[0]
    rows = {}
    for name,rel in MODULES.items():
        source=HERE/rel
        obj=destination/(name+".o")
        lib=destination/(name+".so")
        receipt=json.loads(subprocess.check_output([sys.executable,"-B","-m","hepta","build","--backend",
                       "native","--kind","object",source,"-o",obj],cwd=compiler,
                       env={**os.environ,"PYTHONPATH":str(compiler)}))
        if not receipt["ok"] or receipt["artifact_sha256"]!=digest(obj):
            raise ValueError(rel)
        subprocess.run(["ld","-shared","-z","noexecstack","-o",lib,obj],check=True)
        rows[name]={"source":rel,"source_sha256":digest(source),"object_sha256":digest(obj),
                    "shared_sha256":digest(lib),"object_bytes":obj.stat().st_size,
                    "machine_text_bytes":receipt["machine_text_bytes"],
                    "machine_text_sha256":receipt["machine_text_sha256"]}
    return {"compiler":REV,"linker":linker,"modules":rows}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("compiler",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    print(json.dumps(build(args.compiler.resolve(),args.output.resolve()),indent=2,sort_keys=True))
