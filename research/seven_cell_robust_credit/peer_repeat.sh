#!/usr/bin/env bash
# All inputs are pinned by commit, repository path and Git object id.
set -euo pipefail
umask 077
target=$1
python3 -B -S - "$target" <<'PY'
from pathlib import Path
import subprocess
import sys
from peer_mixture import PINS
root = Path(sys.argv[1])
root.mkdir(mode=0o700)
cmd = ["git","-C",str(root)]
subprocess.run(cmd+["init","--quiet","--bare"],check=True)
subprocess.run(cmd+["remote","add","origin","https://github.com/TrillionniumFoundation/hepta-private-ci.git"],check=True)
revs = sorted({r for r,p,v in PINS.values()})
blobs = sorted({v for r,p,v in PINS.values()})
for args in [["--depth=1","origin",*revs],["origin",*blobs]]:
    subprocess.run(cmd+["fetch","--no-tags","--filter=blob:none","--no-write-fetch-head",*args],check=True)
for rev,path,oid in PINS.values():
    got = subprocess.check_output(cmd+["--no-lazy-fetch","rev-parse",rev+":"+path]).decode().strip()
    if oid!=got:
        raise ValueError("wrong object")
PY
python3 -B -S peer_mixture.py "$target" | cmp - peer_mixture.json
python3 -B -S peer_check.py "$target" | cmp - peer_check.json
