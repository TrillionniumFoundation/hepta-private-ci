"""Prepare paired isolated hosts from each participant's own existing split."""
import json
import os
from pathlib import Path
import subprocess
import sys

from catalog_controller import PUBLIC
from meter_suite import check,install,sha

HERE = Path(__file__).resolve().parent


def setup(work,old,sensor,role):
    check(role in ("B","AC") and work.is_absolute() and not work.exists())
    check(not (old/("B" if role=="AC" else "AC")).exists())
    work.mkdir(mode=0o700)
    src = work/"sources"
    src.mkdir(mode=0o700)
    for f in HERE.iterdir():
        if f.suffix in (".py",".json",".hepta") and f.is_file() and not f.is_symlink():
            p = HERE/"catalog_build.json" if f.name=="meter_build.json" else f
            (src/f.name).write_bytes(p.read_bytes())
    harness = work/"harness"
    digest = sha((src/"meter_build.json").read_bytes())
    info = install(src,harness,digest)
    if role=="AC":
        public = b"["+b",".join((old/"AC"/f"fremont{y}"/"public").read_bytes().strip()
                                for y in range(2013,2025))+b"]\n"
        check(sha(public)==PUBLIC)
    else:
        check(sha((old/"public_ids").read_bytes())==PUBLIC)
    for arm in ("default","off"):
        def peer(op,*args,data=b""):
            return subprocess.check_output([sys.executable,"-B","-S","meter_peer.py",op,
                                            work/arm,role,*args],cwd=harness,input=data).decode().strip()
        output = peer("install",old/"calendar",sensor)
        if role=="AC":
            check(output=="None")
            output = peer("attach",data=public)
        check(output==PUBLIC)
    return dict(role=role,peer=info["peer"],build=info["build"],public=PUBLIC)


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(setup(*map(Path,sys.argv[1:4]),sys.argv[4]),sort_keys=True))
