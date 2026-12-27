"""Export actual timing windows from the two unmodified six-stage replays."""
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import recorded
from scale_audit import check
from settle_split_check import digest


def capture(root,i):
    local = root/f"growTrial{i}a"
    lock = root/f"growTime{i}a.json"
    result = recorded(f"grow_release{i}.json")
    check(result["actions"]==digest((local/"actions.json").read_bytes()))
    def read(file):
        return json.loads(file.read_bytes())
    clock = read(local/"elapsed")
    check(sorted(clock["action"])==sorted(result["records"]))
    return dict(stage=read(lock),second=clock["prepare"],run=clock["action"],
                selection=read(local/"selector"),actions=result["actions"])


if __name__=="__main__":
    sys.stdout.buffer.write(wire({str(i):capture(Path(sys.argv[1]),i) for i in range(6)}))
