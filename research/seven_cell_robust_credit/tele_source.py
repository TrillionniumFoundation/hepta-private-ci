"""Create an offline simulator subset. The exported object database excludes all task blobs."""
from pathlib import Path
import subprocess
import sys

from project_cases import SOURCES,TAU
from tele_fit import check,read


def extract(repo,dest):
    dest.mkdir(mode=0o700)
    git = ["git","-C",str(repo),"--no-lazy-fetch"]
    sub = ["git","-C",str(dest),"--no-lazy-fetch"]
    subprocess.run(sub+["init","-q","--bare"],check=True)
    src = read("tele_checks.json")["bindings"]
    parents = {p.as_posix() if p!=Path(".") else "" for k in src for p in Path(k).parents}
    objects = {TAU,*src.values()}
    for key in parents:
        objects.add(subprocess.check_output(git+["rev-parse",TAU+":"+key]).decode().strip())
    data = "".join(s+"\n" for s in sorted(objects)).encode()
    pack = subprocess.check_output(git+["pack-objects","--stdout","--quiet","--no-reuse-delta"],input=data)
    subprocess.run(sub+["unpack-objects","-q"],input=pack,check=True)
    ids = set(subprocess.check_output(sub+["cat-file","--batch-all-objects",
              "--batch-check=%(objectname)"]).decode().splitlines())
    check(ids==objects and not ids.intersection(SOURCES["telecom"]),"task-free store")
    check(not subprocess.check_output(sub+["remote"]).strip(),"offline")
    print(len(ids),len(src),"no task objects or remote")


if __name__=="__main__":
    extract(*map(Path,sys.argv[1:]))
