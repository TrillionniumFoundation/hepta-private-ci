"""Copy verified T7 dependencies to a fresh directory, never execute from the archive."""
from hashlib import sha256
import json
from pathlib import Path
import posixpath
import subprocess
import sys

ROOT = "research/cell_system_review_20261227/"
COMMIT = "74e9f8c20024ea907fdd5f74792b8e77c561ac8b"
LOCK = "106657ca19fd31dd5e990d7dbc242627bdc3d0d5"


def check(x):
    if not x:
        raise ValueError("source pin")


def install(repo,out):
    def git(*args):
        return subprocess.check_output(["git","-c","credential.helper=",*args],cwd=repo)
    lock = COMMIT+":"+ROOT+"t7/SOURCE_LOCK.json"
    check(git("rev-parse",lock).decode().strip()==LOCK)
    data = git("show",lock)
    paths = json.loads(data)["files"]
    check(len(paths)==35)
    out.mkdir(mode=0o700)
    for key,digest in paths.items():
        relative = posixpath.normpath("t7/"+key)
        check(relative.split("/")[0] in ("t4","t6","t7"))
        target = out/relative
        raw = git("show",COMMIT+":"+ROOT+relative)
        check(sha256(raw).hexdigest()==digest)
        target.parent.mkdir(exist_ok=True,parents=True)
        with target.open("xb") as f:
            f.write(raw)
    with (out/"t7/SOURCE_LOCK.json").open("xb") as f:
        f.write(data)
    return sha256(data).hexdigest()


if __name__=="__main__":
    print(install(Path(sys.argv[1]),Path(sys.argv[2])))
