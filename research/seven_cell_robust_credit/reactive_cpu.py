"""Repeat the timed comparison without importing the HIA build toolchain."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

PINS={"event_fit.py":"89ae9e5b3b2ad21e029b94c701fc5b3672dcd9fb68a83161e40c748be0c6a985",
      "reactive_check.py":"9046856adbb3276d135b7b8f3f3921e1a3ce9954b543fb72f28f5c243472d662"}
SKIP={"event_fit.py":["from event_kernel import Native,stream"],
      "reactive_check.py":["from candidate_image import Candidate,Streams","from write_interventions import baseline,path"]}


def reproduce(root):
    # The prior code hashes are retained for the original experiment. The copy
    # has its own digest and omits only imports unused by the timed branch.
    src=Path(__file__).resolve().parent
    with TemporaryDirectory() as d:
        folder=Path(d)
        for name in (*PINS,"replay.py","event_data.py","write_adjoint.py","reactive_credit.py",
                     "event_inputs.json","event_lock.json","write_result.json","REACTIVE_PLAN.md"):
            raw=(src/name).read_bytes()
            if name in PINS:
                if sha256(raw).hexdigest()!=PINS[name]:
                    raise ValueError("pinned module")
                for skip in SKIP[name]:
                    match=(skip+"\n").encode()
                    if raw.count(match)!=1:
                        raise ValueError("unexpected imports")
                    raw=raw.replace(match,b"")
            (folder/name).write_bytes(raw)
        data=json.loads(subprocess.check_output([sys.executable,"-B","-E","-s","reactive_check.py","time",root],cwd=d))
        for k in PINS:
            data["pins"][k]=sha256((folder/k).read_bytes()).hexdigest()
    original=json.loads((src/"reactive_time.json").read_bytes())
    for k in original["pins"]:
        if k not in PINS and original["pins"][k]!=data["pins"][k]:
            raise ValueError("implementation change")
    for before,after in [(original["sources"],data["sources"])]+[
            (original["dense"][k],data["dense"][k]) for k in original["dense"]]:
        for name in ("writes","signs","replay_steps","fallback_steps"):
            if before[name]!=after[name]:
                raise ValueError("inconsistent "+name)
    return dict(**data,original_modules=PINS,omitted_imports=SKIP,driver=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(reproduce(Path(sys.argv[1]).resolve()),separators=(",",":"),sort_keys=True))
