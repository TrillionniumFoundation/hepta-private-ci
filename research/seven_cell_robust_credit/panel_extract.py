"""Run the original per-role evidence extractor inside the exact installed suite."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys


def read(work,study,arm,role,half):
    if study not in ("catalog","routed") or arm not in (("default","off") if study=="catalog" else ("default",)):
        raise ValueError("unknown arm")
    if role not in ("AC","B") or half not in ("early","late"):
        raise ValueError("unknown panel")
    begin = 2013 if half=="early" else 2019
    folder = work/"harness"
    def digest(name):
        return sha256((folder/name).read_bytes()).hexdigest()
    if digest("meter_peer.py")!="924f8ec02d4e61b3a89941b51685a24bf855e742582a716a250f98733077842f":
        raise ValueError("peer")
    if digest("meter_build.json")!={"catalog":"54df0fc196f30a17d7d92cf8ddc8735fcfabc4a0fc43ee8c4050dd218839f2fa",
                                    "routed":"191058c2891f4d0718f2ab8aeee3ca60d052b1f97f5f0398c176f97ebad69d42"}[study]:
        raise ValueError("build")
    raw = subprocess.check_output([sys.executable,"-B","-S","meter_peer.py","export",
                                   work/arm,role,str(begin),str(begin+6)],cwd=folder)
    values = json.loads(raw)
    if [v["meter"]["year"] for v in values]!=list(range(begin,begin+6)):
        raise ValueError("years")
    if not all(v["meter"]["role"]==role and v["meter"]["success"] for v in values):
        raise ValueError("role")
    return raw


if __name__=="__main__":
    sys.stdout.buffer.write(read(Path(sys.argv[1]).resolve(),*sys.argv[2:]))
