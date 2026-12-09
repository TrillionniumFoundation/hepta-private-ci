"""Dedicated isolated, single-attempt study owner; preserve all physical outputs."""
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import traceback
from pathlib import Path

owner=Path(__file__).resolve().parent
base=owner.parent
old=base/"word-order-grid-study-v1"
src=old/"actual/patched-source"
retained=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9/proper-learning-kaggle-qualification-readback-v1/retained")
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","PYTHONPATH":os.pathsep.join([str(src),str(old)]),"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1"}
with (owner/"CLAIM.json").open("x") as f:
    json.dump({"plan":sha(owner/"PLAN.json"),"source":sha(owner/"SOURCE_MANIFEST.json"),"python":sys.executable},f)
    f.flush();os.fsync(f.fileno())
try:
    cmd=[sys.executable,"-B",str(owner/"run_editing.py"),"--owner",str(owner),"--source",str(src),"--data",str(retained),"--grid",str(base/"natural-grid-probe-v1/sequence-inputs.tar.xz"),"--previous",str(old)]
    with (owner/"stdout").open("xb") as out,(owner/"stderr").open("xb") as err:
        subprocess.run(cmd,cwd=owner,env=env,stdout=out,stderr=err,check=True)
    status="complete"
except Exception:
    (owner/"LAUNCH_FAILURE.txt").write_text(traceback.format_exc())
    status="failed"
paths=sorted(p for p in owner.rglob("*") if p.is_file())
archive=owner/"complete-original.tar.gz"
with tarfile.open(archive,"x:gz",compresslevel=3) as t:
    for p in paths:t.add(p,arcname=p.relative_to(owner).as_posix(),recursive=False)
with tarfile.open(archive,"r|gz") as t:
    seen=set()
    for m in t:
        assert m.isfile() and m.name not in seen and hashlib.sha256(t.extractfile(m).read()).hexdigest()==sha(owner/m.name)
        seen.add(m.name)
    assert seen=={p.relative_to(owner).as_posix() for p in paths}
receipt={"status":status,"members":len(paths),"bytes":archive.stat().st_size,"sha256":sha(archive),"all_members_read":True}
(owner/"RETENTION.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
print(json.dumps(receipt))
if status!="complete":raise SystemExit(1)
