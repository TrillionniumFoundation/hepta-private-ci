"""Ingest on the media side after the policy lock. No model invocation."""

import argparse
import os
from pathlib import Path

import numpy as np

import live_io
import holdout as h


def stage(home,metadata,media,workspace,version):
    h.locked(home,workspace)
    controls=h.validate_plan(workspace)
    if h.rg.sha(workspace/"policies.json")!=version:
        raise ValueError("policy release")
    source,info,_=h.rg.roster(metadata,media,h.rg.c.GROUPS["final"])
    if info!=h.read(h.PANEL)["split"]["final"]:
        raise ValueError("wrong intake")
    a=source["audio"][:,:7]
    v=source["video"][:,:7]
    del source
    if (
        2*len(a)!=sum(controls["counts"]) or
        h.stamp(dict(audio=a[:,:4],video=v[:,:4]))!=h.read(workspace/"counts.json")["prefix"]
    ):
        raise ValueError("different prefix")
    allowed=np.random.default_rng(h.FAIL_SEED).integers(8,size=(2*len(a),2))!=0
    # This manifest remains inside the private provider. Its single digest
    # binds the version of all segments and responses on a cold restart.
    signature=dict(
        policy=version,
        audio=[h.digest(x[4:7].tobytes()) for x in a],
        video=[h.digest(x[4:7].tobytes()) for x in v],
        outcomes=allowed.astype(int).tolist(),
    )
    tag=h.digest(h.text(signature))
    out=workspace/"ingest"
    live_io.store(out,a,v,allowed,tag)
    token=h.save(out/"reference.json",signature)
    if token!=tag:
        raise ArithmeticError("tag")
    receipt=dict(
        policy=version,stamp=tag,prefix=h.rg.sha(out/"prefix.npz"),
        pulse=h.FAIL_SEED,rows=len(allowed),source=h.rg.sha(Path(__file__)),
    )
    print(h.save(workspace/"service_source.json",receipt))


class Provider(live_io.Provider):
    def __init__(self,folder,tag,version):
        p=folder/"reference.json"
        if h.rg.sha(p)!=tag:
            raise ValueError("unbound media")
        self.reference=h.read(p)
        if self.reference["policy"]!=version:
            raise ValueError("cohort")
        super().__init__(folder,tag)

    def read(self,i,n,part):
        payload=super().read(i,n,part)
        if bool(payload)!=bool(self.reference["outcomes"][i][n]):
            raise ValueError("stale availability")
        if payload and h.digest(payload)!=self.reference[("audio","video")[part-1]][i//2]:
            raise ValueError("changed segment")
        return payload


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for field in ("home","metadata","media","workspace"):
        p.add_argument(field,type=Path)
    p.add_argument("version")
    os.umask(0o077)
    stage(**vars(p.parse_args()))
