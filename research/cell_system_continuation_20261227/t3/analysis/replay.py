"""Repeat the frozen T3 entry under its own declared child limits."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

source=Path(sys.argv[1]).resolve()
destination=Path(sys.argv[2]).resolve()
expected="c312a4186649f2f96eda51527c5d6666666b1e467a91875aebde86cee80f9c96"
if hashlib.sha256(source.read_bytes()).hexdigest()!=expected:
    raise ValueError("Frozen cloud source differs")
destination.mkdir(parents=True,exist_ok=False)
started=time.time()
with (destination/"launcher.stdout").open("xb") as stdout, (destination/"launcher.stderr").open("xb") as stderr:
    completed=subprocess.run([sys.executable,"-B",str(source)],cwd=destination,stdout=stdout,stderr=stderr,timeout=270)
report={"source_sha256":expected,"command":[sys.executable,"-B",str(source)],
        "started_unix":started,"finished_unix":time.time(),"launcher_exit_code":completed.returncode}
(destination/"REPLAY_INVOCATION.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
print(json.dumps(report,sort_keys=True))
