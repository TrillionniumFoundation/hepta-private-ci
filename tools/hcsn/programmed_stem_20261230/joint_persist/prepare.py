"""Copy only the frozen upstream files from a local checkout. No network."""
from pathlib import Path
import hashlib,json,sys
D=Path(__file__).resolve().parent
if __name__=="__main__":
    root=Path(sys.argv[1]).resolve()
    dst=D.parent.parent/"work"/"joint_persist"/"source"
    entries=json.loads((D/"UPSTREAM.json").read_text())["fixed"]
    files={}
    for rel,expected in entries.items():
        path=(root/rel).resolve()
        if not path.is_relative_to(root) or not rel.startswith("tools/hcsn/"):
            raise ValueError("unexpected path")
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError(rel)
        files[rel]=raw
    dst.mkdir(exist_ok=False,parents=True)
    for rel,raw in files.items():
        p=dst/rel;p.parent.mkdir(exist_ok=True,parents=True)
        with p.open("xb") as f:f.write(raw)
    print(len(entries))
