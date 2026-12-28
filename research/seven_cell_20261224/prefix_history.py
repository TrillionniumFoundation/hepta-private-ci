"""Read a copy of the already-retained CJ04 cohort and old guarded buffers. No port."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

UPSTREAM = "102190b01115d828a8b075a479f8a5fe4fd77313"
ARCHIVE = "6893624cf7093d41a7dc2cfb79bb1a2544926148b24cc1ed29f9aaa12df25e12"
ORIGINAL = "5ee44f4194a89f1c7c06beeb6abca0f6e5b1c7b0920abfc859a7c001328e85ed"


def check(ok):
    if not ok:
        raise ValueError("historical inventory, receipt or numerical assertion failed")


def inventory(folder):
    return {f.relative_to(folder).as_posix():sha256(f.read_bytes()).hexdigest()
            for f in folder.rglob("*") if f.is_file()}


def inspect(exe,history,manifest,qualification):
    raw = manifest.read_bytes()
    check(sha256(raw).hexdigest()==ARCHIVE)
    known = json.loads(gzip.decompress(raw))["files"]
    check(inventory(history)==known)
    calls = qualification/"calls"/"prefix64"
    retained = inventory(calls)
    actual = (calls/"output.after.bin").read_bytes()[16:208]
    check(sha256(actual).hexdigest()==ORIGINAL and actual==(qualification/"output.bin").read_bytes())
    check((calls/"input.frame.bin").read_bytes()==(qualification/"frame.bin").read_bytes())
    with TemporaryDirectory() as name:
        copy = Path(name)/"owner"
        shutil.copytree(history,copy)
        check(inventory(copy)==known)
        results = []
        for _ in range(2):
            result = subprocess.check_output([exe,copy,calls],timeout=60)
            results.append(json.loads(result))
            check(inventory(copy)==known==inventory(history) and inventory(calls)==retained)
    a,b = results
    check(a==b and a["new_native_calls"]==0 and a["prefixes"]==64 and not a["authority"])
    history = a["history"]
    check([r[0] for r in history]==list(range(1,65)))
    unit = (2**22//16)**2
    for n,k,before,after in history:
        check(k==n*(1<<17) and before==n*unit and 64*after==n*unit*(n-8)**2)
    return dict(upstream=UPSTREAM,output=ORIGINAL,owner_files=len(known),retained_files=len(retained),
                cold_processes=2,unchanged=True,report=a,
                improvements=sum(r[3]<r[2] for r in history),ties=sum(r[3]==r[2] for r in history),
                harmful=sum(r[3]>r[2] for r in history),first_harm=min(r[0] for r in history if r[3]>r[2]))


if __name__=="__main__":
    print(json.dumps(inspect(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
