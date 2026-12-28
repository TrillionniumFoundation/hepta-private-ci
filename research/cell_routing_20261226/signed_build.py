"""Build an isolated research entry on top of exactly the reviewed mathematical helpers."""
from pathlib import Path
import json
import runpy
import sys

from interval_build import COMPILER, PROBE, REV, check, digest

HERE = Path(__file__).resolve().parent
PIN = "c88559a356bf721ed4a124d9c88f232ef11a12d1a9669f0eb77b6f83022dd8e0"


def assemble(source, entry="signed_math_entry.hepta"):
    check(digest(source)==PIN,"Chain binary64 helper source")
    helpers = source.read_bytes().split(b"\nfn fp64_read(",1)[1]
    return ((HERE/entry).read_bytes()+(HERE/"signed_sum.hepta").read_bytes()+
            b"fn fp64_read("+helpers)


def build(tool,compiler,probe,source,destination,entry="signed_math_entry.hepta"):
    import subprocess
    check(digest(compiler)==COMPILER and digest(probe)==PROBE,"builder")
    check(subprocess.check_output(["git","rev-parse","HEAD"],cwd=tool,text=True).strip()==REV,
          "compiler source")
    check(not subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],cwd=tool),
          "local edits")
    sys.path.insert(0,str(tool))
    build_kernel = runpy.run_path(str(probe))["build_kernel"]
    raw = assemble(source,entry)
    destination.mkdir(mode=0o700)
    (destination/"program.hepta").write_bytes(raw)
    reports = []
    for j in range(2):
        stage = destination / f"build{j}"
        stage.mkdir(mode=0o700)
        lib,receipt = build_kernel(raw,compiler.read_bytes(),stage)
        check(not receipt["python_emitter_used"] and not receipt["fallback_used"]
              and digest(lib)==receipt["artifact_sha256"],"native")
        reports.append(receipt)
    check(reports[0]==reports[1],"double build")
    (destination/"kernel.so").write_bytes(lib.read_bytes())
    report = dict(tool=REV,compiler=COMPILER,probe=PROBE,chain=PIN,
                  program=digest(destination/"program.hepta"),native=reports[0])
    (destination/"build.json").write_text(json.dumps(report,sort_keys=True)+"\n")
    print(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    build(*(Path(s).resolve() for s in sys.argv[1:6]),*sys.argv[6:])
