"""Run each Rust test in a new process, as required by the process-global Codex home."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from cache_tasks import require
from settle_service import TEST


def run(binary):
    image = sha256(binary.read_bytes()).hexdigest()
    def names(*options):
        result = subprocess.run([binary,"--list","--format","terse",*options],timeout=30,
                                capture_output=True,check=True)
        lines = result.stdout.decode().splitlines()
        require(all(line.endswith(": test") for line in lines),"test list")
        return [v.removesuffix(": test") for v in lines]
    tests,ignored = names(),names("--ignored")
    require(ignored==[TEST] and len(tests)==len(set(tests))==25 and TEST in tests,"discovery")
    passed = []
    for name in tests:
        if name in ignored:
            continue
        p = subprocess.run([binary,"--exact",name,"--test-threads=1"],timeout=180,capture_output=True)
        require(p.returncode==0 and f"test {name} ... ok".encode() in p.stdout and b"1 passed" in p.stdout,name)
        passed.append(name)
    require(image==sha256(binary.read_bytes()).hexdigest(),"test image")
    return dict(sha=image,passed=passed,external=ignored)


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
