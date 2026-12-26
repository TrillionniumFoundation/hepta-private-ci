"""Add optional ephemeral offline registry support. The uncompressed research payload stays fixed."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent


def attach(script,folder,target):
    offline=(HERE/"rust_offline.py").read_text()
    reduced=(HERE/"rust_reduced.lock").read_text()
    code=script.read_text()
    marker='    compiler = invoke("compiler"'
    if code.count(marker)!=1:
        raise ValueError("driver")
    inserted='    out["registry"] = vendored(root,env,files["Cargo.lock"],'+json.dumps(reduced)+',Path('+json.dumps(folder)+'))\n'
    inserted+='    if out["registry"]["missing"]:\n        return out\n'
    raw=(offline+"\n"+code.replace(marker,inserted+marker)).encode("ascii")
    if len(raw)>=1048576:
        raise ValueError("capacity")
    with target.open("xb") as f:
        f.write(raw)
    print(len(raw),sha256(raw).hexdigest())


if __name__=="__main__":
    attach(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]))
