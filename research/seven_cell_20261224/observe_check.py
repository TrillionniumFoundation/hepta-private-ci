"""Run the scoped example, then replay in independent processes on private copies."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from native_evidence import check

CASES = (
    ("first","experience.bin",0),("first","dataset.bin",18),("first","candidate.bin",90),
    ("first","cheap.bin",8),("first","purchases.bin",0),("first","verdict.bin",0),
    ("first","selected.bin",10),("first","s3.receipt",10),("first","proposal.digest",3),
    ("first","cursor.readback",0),("first","next.bin",48),("first","s6.head",0),
    ("second","parent.bin",5),("second","s3.head",18),("second","purchases.bin",None),
    ("second","next.bin.readback",0),("second","next.bin",0),("second","next.bin",None),
    ("second","selected.digest",6),("second","s5.receipt",None),
)


def inventory(path):
    return {str(p.relative_to(path)):sha256(p.read_bytes()).hexdigest()
            for p in sorted(path.rglob("*")) if p.is_file()}


def run(exe,code,libs,data,target):
    def call(where,live=False,valid=True):
        cmd = [exe,"run" if live else "replay",sys.executable if live else "/unused",
               code,libs,data if live else "/unused",where]
        proc = subprocess.run(cmd,capture_output=True,timeout=600)
        if valid and proc.returncode:
            raise ValueError(proc.stderr.decode(errors="replace")[-800:])
        if not valid:
            check(proc.returncode!=0 and not proc.stdout.strip(),"accepted damaged run")
        return proc.stdout

    check(not target.exists(),"fresh experiment")
    live = call(target,live=True)
    before = inventory(target)
    cold = call(target)
    check(live==cold and before==inventory(target),"independent immutable readback")
    report = json.loads(live)
    a,b = report["cycles"]
    check(a["adopted"] and not b["adopted"] and a["parent_bundle"]!=a["active_bundle"]
          and a["active_bundle"]==b["parent_bundle"]==b["active_bundle"]!=b["candidate_bundle"]
          and a["selected"]==b["selected"] and a["next_output"]!=b["next_output"]
          and a["state"]==b["state"]=="UsedByNextTask","lineage")
    errors = []
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        for idx,(tag,name,position) in enumerate(CASES):
            folder = Path(tmp)/str(idx)
            shutil.copytree(target,folder)
            path = folder/tag/name
            if position is None:
                path.unlink()
            else:
                raw = bytearray(path.read_bytes())
                raw[position] ^= 1
                path.write_bytes(raw)
            call(folder,valid=False)
            errors.append([tag,name,position])
    check(cold==call(target) and before==inventory(target),"originals changed")
    report.update(replay_equal=True, files=len(before),rejected=errors,
                  execution_sha256=sha256(exe.read_bytes()).hexdigest(),
                  inventory_sha256=sha256(json.dumps(before,sort_keys=True).encode()).hexdigest())
    return report


if __name__=="__main__":
    result = run(*(Path(p).resolve() for p in sys.argv[1:6]))
    print(json.dumps(result,indent=2,sort_keys=True))
