"""Build the negative-fact verifier and compare it with both frozen stages."""
from pathlib import Path
import json
import sys
from subprocess import run, PIPE
from tempfile import TemporaryDirectory

from .actions import ROOT, prior, check, digest, bench


def main(packet, early):
    clock = bench.clock()
    spec = json.loads((ROOT/"actions.json").read_bytes())
    check(digest(packet) == spec["packet"] and digest(early) == spec["early"])
    with TemporaryDirectory(prefix="absence-") as tmp:
        exe = Path(tmp)/"absence"
        run(["g++", *bench.FLAGS, str(ROOT/"absence.cc"), "-o", str(exe)], check=True)
        timing = dict(compile=bench.elapsed(clock))
        binary = digest(exe)
        clock = bench.clock()
        report = json.loads(run([str(exe), str(packet), str(early)], check=True, stdout=PIPE).stdout)
        timing["execute"] = bench.elapsed(clock)
    base = json.loads((ROOT/"results.json").read_bytes())["summary"]
    for label, key in (("three", "3"), ("five", "5")):
        item = report[label]
        old = base[key][0]
        check(item["settled"] == old[0][7]+old[1][7])
        check(item["witnesses"] == item["excluded"] == sum(item["by_layer"]))
    files = {k: digest(ROOT/k) for k in ("results.json", "absence.cc", "absence.py")}
    return dict(summary=report, source=files, executable=binary), timing


if __name__ == "__main__":
    check(len(sys.argv) == 4)
    prior.store(*main(Path(sys.argv[2]), Path(sys.argv[3])))
