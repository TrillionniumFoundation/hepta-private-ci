"""Compile and validate the explicit completions and the packed representation."""
import json
from pathlib import Path
from subprocess import PIPE, run
import sys
from tempfile import TemporaryDirectory

from ..student_teacher_crossedits import bench
from .actions import ROOT, check, digest, store


def main(packet, early):
    t = bench.clock()
    frozen = json.loads((ROOT/"actions.json").read_bytes())
    check(digest(packet) == frozen["packet"] and digest(early) == frozen["early"])
    reference = json.loads((ROOT/"results.json").read_bytes())["archive"]["overall"]
    with TemporaryDirectory(prefix="crosscert-") as folder:
        executable = Path(folder)/"labels"
        run(["g++", *bench.FLAGS, str(ROOT/"labels.cc"), "-o", str(executable)], check=True)
        compile_cost = bench.elapsed(t)
        binary = digest(executable)
        t = bench.clock()
        result = json.loads(run([str(executable), str(packet), str(early)],
                                stdout=PIPE, check=True).stdout)
        execute_cost = bench.elapsed(t)
    for step, name in (("3", "three"), ("5", "five")):
        observed = result[name]
        old = reference[step]["unique"]
        check(observed["ones"] == old["bound_on"] and observed["zeros"] == old["bound_off"])
        check(observed["pending"] == old["bound_pending"])
        check(observed["changed_binding"] == old["broad_pending"]-old["bound_pending"])
        check(observed["changed_to_no"] == observed["ones"])
        check(observed["unions"] == observed["requests"] == old["total"])
    sources = {k: digest(ROOT/k) for k in ("actions.json", "results.json", "labels.cc", "labels.py")}
    return dict(source=sources, native=result, executable=binary, flags=bench.FLAGS), dict(
                    compile=compile_cost, execute=execute_cost)


if __name__ == "__main__":
    check(len(sys.argv) == 4)
    store(*main(Path(sys.argv[2]), Path(sys.argv[3])))
