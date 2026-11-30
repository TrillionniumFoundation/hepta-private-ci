"""Assemble a new provider envelope; never edit or redraw the original job."""
import base64
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def build(config,original,source_root=ROOT):
    files={name:Path(source_root,name).read_bytes()for name in ("owner.py","owned_group.py")}
    files["original_job.py"]=original
    capsule=dict(config=config,files={name:dict(**pin(raw),base64=base64.b64encode(raw).decode())for name,raw in files.items()})
    source=Path(source_root,"bootstrap.py").read_bytes()
    raw=source+b"\nrun(json.loads("+repr(json.dumps(capsule,separators=(",",":"))).encode()+b"))\n"
    if len(raw)>2*1024*1024:raise ValueError("complete private provider source exceeds original2MiB API limit")
    compile(raw,"sealed_kaggle_job.py","exec")
    return raw
if __name__=="__main__":
    config=json.loads(Path(sys.argv[1]).read_bytes());original=Path(sys.argv[2]).read_bytes()
    if pin(original)!=config["original_code"]:raise ValueError("whole original code identity")
    raw=build(config,original)
    with Path(sys.argv[3]).open("xb")as f:f.write(raw);f.flush();__import__("os").fsync(f.fileno())
    print(json.dumps(dict(provider_source=pin(raw),original_code=pin(original),new_entropy=0,new_science=0)))
