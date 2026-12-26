"""Finish the last uncovered training speaker from its high-index groups."""

import argparse
import os
from pathlib import Path

import appraise
import resume_range
from second_reader import link_checked


def backfill(home,work,identity,tmp):
    c = appraise.c
    c.get = resume_range.read_range
    order = c.GROUPS["train"]
    if list(order[7:10])!=[29,17,19]:
        raise ValueError("split")
    if not all((work/"speaker19"/f"batch{i:02d}.npz").is_file() for i in range(16)):
        raise ValueError("second reader not done")
    tmp.mkdir(mode=0o700,exist_ok=True)
    name="directory17.zip.tail"
    link_checked(home/"record.json",tmp/"record.json")
    link_checked(identity/name,tmp/name)
    link_checked(identity/name,home/name)
    incoming=work/"speaker17"
    incoming.mkdir(mode=0o700,exist_ok=True)
    for i in range(15,0,-1):
        def approaching():
            return (incoming/f"batch{i-1:02d}.npz").exists()
        if approaching():
            break
        q=f"batch{i:02d}.npz"
        if not (incoming/q).is_file():
            appraise.check(tmp,tmp,17,[i])
            if approaching():
                break
            link_checked(tmp/"speaker17"/q,incoming/q)
        appraise.check(home,work,17,[i])
        print("linked",i,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("home","work","identity","tmp"):
        p.add_argument(name,type=Path)
    os.umask(0o077)
    backfill(**vars(p.parse_args()))
