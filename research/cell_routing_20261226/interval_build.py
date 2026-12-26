"""Build two HIA programs with the source-locked existing Chain builder and bootstrap."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
from time import monotonic_ns as clock

HERE = Path(__file__).resolve().parent
PROBE = "000d1d9a6a5fccbd6d52677bc4f57b0cc8fdaec4822b303e8e4a970409c5ce27"
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
REV = "f33d8da316de8fdf27b504371f1a5310997ff548"
PROGRAMS = {
    "join_interval": "be6d6ec077aa5a4b67b39700c14083cf937ed156e2ca59c5f5fb765e84014774",
    "select_interval": "5dfc716227cc53b1be9e4c578e4b76bce14c179d9ebf5c53792c888280b25d3a",
}


def check(ok,why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def build(tool,executable,probe,dest):
    started = clock()
    check(digest(probe)==PROBE and digest(executable)==COMPILER,"compiler inputs")
    for args,expected in [(("rev-parse","HEAD"),REV),(("status","--porcelain","--untracked-files=no"),"")]:
        git = subprocess.run(["git",*args],capture_output=True,cwd=tool,check=True)
        check(git.stdout.decode().strip()==expected,"revision")
    sys.path.insert(0,str(tool))
    build_kernel = runpy.run_path(str(probe))["build_kernel"]
    dest.mkdir(mode=0o700)
    result = {}
    for name,h in PROGRAMS.items():
        raw = (HERE/(name+".hepta")).read_bytes()
        check(sha256(raw).hexdigest()==h,"program")
        for j in range(2):
            stage = dest/(name+str(j))
            stage.mkdir(mode=0o700)
            lib,receipt = build_kernel(raw,executable.read_bytes(),stage)
            check(digest(lib)==receipt["artifact_sha256"] and not receipt["python_emitter_used"]
                  and not receipt["fallback_used"],"native")
            check(result.setdefault(name,receipt)==receipt,"repeat build")
        (dest/(name+".so")).write_bytes(lib.read_bytes())
    record = dict(programs=PROGRAMS,compiler=COMPILER,probe=PROBE,revision=REV,results=result,
                  build_wall_ns=clock()-started)
    (dest/"build.json").write_text(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n")
    return record


if __name__=="__main__":
    print(json.dumps(build(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
