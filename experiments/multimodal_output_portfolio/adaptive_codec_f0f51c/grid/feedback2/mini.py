"""Restage only the first eight C recordings for the 16-client measurement."""

import argparse
import os
from pathlib import Path
import tempfile

import cohorts
import holdout as h
import live_joint as live
import study as s


def create(folder,version,proof,admission):
    live.grade_joint.confirm(version,proof)
    raw=cohorts.open_bank(s.DATA,s.OUT,"C",admission)
    note=live.prepare(folder/"mini",{k:x[:8] for k,x in raw.items()},version,admission)
    if note["requests"]!=16:
        raise ValueError("mini roster")
    return h.save(folder/"mini.json",note)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("pins",nargs=3)
    p.add_argument("--verify",action="store_true")
    args=p.parse_args()
    os.umask(0o077)
    if args.verify:
        with tempfile.TemporaryDirectory(dir=live.OUT) as d:
            digest=create(Path(d),*args.pins)
            if digest!=s.sha(live.OUT/"mini.json"):
                raise ValueError("reproduction")
    else:
        digest=create(live.OUT,*args.pins)
    print(digest,flush=True)
