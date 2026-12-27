"""Seal twenty information scopes against the published early-action file."""
from pathlib import Path
import json
import sys
from subprocess import PIPE, run
from tempfile import TemporaryDirectory
from ..student_teacher_crossedits import bench
from ..student_teacher_crosscert import actions as prior

ROOT = Path(__file__).parent
NAMES = ["dictionary", "nonempty", "singleton", "source_count", "slot_count",
         "counts", "source_set", "slot_set"] + [
             f"{tag}_{k}" for tag in ("only", "omit") for k in ("H", "S1", "S2", "S4", "S8", "R")]
check, digest = prior.check, prior.digest


def launch(path, early, target):
    time = bench.clock()
    fixed = prior.ROOT/"actions.json"
    evidence = json.loads(fixed.read_bytes())
    check(digest(path) == evidence["packet"] and digest(early) == evidence["early"])
    with TemporaryDirectory(prefix="crossscope-") as work:
        exe = Path(work)/"scope"
        run(["g++", *bench.FLAGS, str(ROOT/"scope.cc"), "-o", str(exe)], check=True)
        cost = dict(compile=bench.elapsed(time))
        binary = digest(exe)
        with target.open("xb"):
            pass
        time = bench.clock()
        result = json.loads(run([str(exe), str(path), str(early), str(target)],
                                check=True, stdout=PIPE).stdout)
        cost["run"] = bench.elapsed(time)
    check(target.stat().st_size == evidence["unique"]*5 and len(result["bytes"]) == len(NAMES))
    check(result["three"]["requests"] == result["five"]["requests"] == evidence["unique"]//2)
    files = {k: digest(ROOT/k) for k in ("PLAN.md", "actions.py", "scope.cc")}
    return dict(frozen=digest(fixed), early=evidence["early"], packet=evidence["packet"],
                executable=binary, programs=files, tags=NAMES, columns=[
                    "keys", "fully_inferred", "confirmed", "possibly_missing"],
                result=result, predictions=digest(target)), cost


if __name__ == "__main__":
    check(len(sys.argv) == 5)
    prior.store(*launch(*map(Path, sys.argv[2:])))
