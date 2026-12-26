"""Run one layer inside a participant's local, private directory."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from route_worker import canonical,participants,require,worker


def apply(base,rank,part,raw,lost):
    ids = part["ids"]
    require(part["run"]==participants(ids),"membership")
    require(not base.is_symlink() and base.stat().st_mode&0o077==0,"private participant folder")
    payload = json.loads(raw)
    require(canonical(payload)==raw,"canonical request")
    out,repeat = worker(base,(base/"shard.bin").read_bytes(),rank,ids,payload)
    b = canonical(out)
    print(json.dumps([repeat,len(b),sha256(b).hexdigest()]),file=sys.stderr)
    return b"stored" if lost else b


if __name__=="__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser()
    cli.add_argument("local",type=Path)
    cli.add_argument("rank",type=int,choices=range(4))
    cli.add_argument("manifest",type=Path)
    cli.add_argument("--lose-response",action="store_true")
    args = cli.parse_args()
    request = sys.stdin.buffer.read(65537)
    require(len(request)<=65536,"request limit")
    sys.stdout.buffer.write(apply(args.local,args.rank,json.loads(args.manifest.read_bytes()),
                                  request,args.lose_response))
