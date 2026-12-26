"""Process every selected member and report unusable media without replacement."""

import argparse
import json
import os
from pathlib import Path

import catalogue as c
import extract_grid as x
import numpy as np
import resume_range
import roster_grid as rg


def fetch(home, work, identity):
    c.get = resume_range.read_range
    if (work/"final_check.json").exists():
        raise FileExistsError("final already verified")
    path = work/"final_selection.json"
    if path.exists():
        raise FileExistsError(path)
    people = c.GROUPS["final"]
    status = {}
    for n in people:
        tail = f"directory{n}.zip.tail"
        if not (home / tail).exists():
            os.link(identity / tail, home / tail)
        if rg.sha(home / tail)!=rg.sha(identity / tail):
            raise ValueError("index")
        quality = []
        for i,group in enumerate(c.selected(home,n)):
            count = x.process(home,work,n,i,group)
            with np.load(work/f"speaker{n:02d}"/f"batch{i:02d}.npz",allow_pickle=False) as bank:
                if (
                    bank["sha"].shape!=(8,) or bank["good"].shape!=(8,)
                    or not np.array_equal(bank["good"],bank["reason"]=="")
                    or int(bank["good"].sum())!=count
                ):
                    raise ValueError("missing or mislabeled failure")
                if not set(bank["reason"].tolist()) <= {"","too short","clock","video gap","sound gap"}:
                    raise ValueError("inspect other failures")
            quality.append(count)
        status[n] = quality
        print("verified",n,sum(quality),flush=True)
    bank,info,seen = rg.roster(home,work,people)
    if len(seen)!=len(people)*128 or len(bank["actor"])!=sum(map(sum,status.values())):
        raise ArithmeticError("coverage")
    cells = np.bincount(4*bank["labels"][:,0]+bank["labels"][:,1],minlength=16)
    receipt = {"counts":status,"usable_cells":cells.tolist(),"inventory":info}
    with path.open("x") as f:
        json.dump(receipt,f,sort_keys=True,indent=2)
        f.write("\n")
    print("panel",info,flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("home","work","identity"):
        p.add_argument(key,type=Path)
    os.umask(0o077)
    fetch(**vars(p.parse_args()))
