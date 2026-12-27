"""Compile one receiver suite, keep timings and exact source digests. No remote I/O."""
import json
from pathlib import Path
from subprocess import PIPE, run
import sys
from tempfile import TemporaryDirectory

from ..student_teacher_crossedits import bench as old

HERE = Path(__file__).parent
require = old.require


def launch(path, driver):
    start = old.clock()
    fixture = json.loads((old.HERE/"input.json").read_bytes())
    require(path.stat().st_size == fixture["bytes"] and old.digest(path) == fixture["packet"])
    baseline = json.loads((old.HERE/"results.json").read_bytes())
    require(old.digest(old.HERE/"compare.cc") == baseline["source"]["compare.cc"])
    files = {key: old.digest(HERE/key) for key in
             ("PLAN.md", "run.py", "layout.hpp", "minimal.cc", driver)}
    timer = {}
    native = {}
    outputs = {}
    with TemporaryDirectory(prefix="crossshards-") as root:
        for name in ("minimal.cc", driver):
            t = old.clock()
            cmd = Path(root)/name.replace(".cc", "")
            run(["g++", *old.FLAGS, str(HERE/name), "-o", str(cmd)], check=True)
            timer["build_"+name] = old.elapsed(t)
            native[name] = [old.digest(cmd), cmd.stat().st_size]
            t = old.clock()
            args = [str(cmd)] if name == "minimal.cc" else [str(cmd), str(path)]
            outputs[name] = json.loads(run(args, stdout=PIPE, check=True).stdout)
            timer["execute_"+name] = old.elapsed(t)
    version = run(["g++", "--version"], stdout=PIPE, check=True).stdout.decode().splitlines()[0]
    timer["total"] = old.elapsed(start)
    return dict(source=files, reader=baseline["source"]["compare.cc"], packet=fixture["packet"],
                compiler=version, flags=old.FLAGS, native=native,
                boundary=outputs["minimal.cc"], test=outputs[driver]), timer


def save(path, report, timer):
    with Path(path).open("x") as stream:
        print(json.dumps(timer, sort_keys=True, indent=2), file=stream)
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    require(len(sys.argv) == 3)
    result, cost = launch(Path(sys.argv[2]), "check.cc")
    require(len(result["test"]) == 8)
    save(sys.argv[1], result, cost)
