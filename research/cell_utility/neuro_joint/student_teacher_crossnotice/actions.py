"""Seal all binary actions before pairing with the published archive."""
import json
from pathlib import Path
from subprocess import run, PIPE
from tempfile import TemporaryDirectory
import sys

from ..student_teacher_crossshards import run as previous

old, check = previous.old, previous.require
HERE = Path(__file__).parent


def prepare(packet, target):
    tick = old.clock()
    spec = json.loads((old.HERE/"input.json").read_bytes())
    check(old.digest(packet) == spec["packet"] and not target.exists())
    before = json.loads((previous.HERE/"check.json").read_bytes())
    check(old.digest(old.HERE/"compare.cc") == before["reader"])
    check(old.digest(previous.HERE/"layout.hpp") == before["source"]["layout.hpp"])
    clocks = {}
    with TemporaryDirectory(prefix="notice-") as work:
        exe = Path(work)/"notice"
        t = old.clock()
        run(["g++", *old.FLAGS, str(HERE/"notice.cc"), "-o", str(exe)], check=True)
        clocks["build"] = old.elapsed(t)
        binary = old.digest(exe)
        t = old.clock()
        with target.open("xb"):
            pass
        rows = json.loads(run([str(exe), str(packet), str(target)], stdout=PIPE,
                              check=True).stdout)
        clocks["decisions"] = old.elapsed(t)
    total = sum(r["states"]*r["models"] for r in spec["records"])
    check(total == 3764592 and target.stat().st_size == total*6 and len(rows) == 6)
    files = {k: old.digest(HERE/k) for k in ("PLAN.md", "notice.cc", "actions.py")}
    report = dict(records=rows, packet=spec["packet"], sources=files,
                  previous=old.digest(previous.HERE/"check.json"), executable=binary,
                  flags=old.FLAGS, decision=old.digest(target), size=target.stat().st_size)
    clocks["total"] = old.elapsed(tick)
    return report, clocks


if __name__ == "__main__":
    check(len(sys.argv) == 4)
    previous.save(sys.argv[1], *prepare(Path(sys.argv[2]), Path(sys.argv[3])))
