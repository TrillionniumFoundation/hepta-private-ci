"""Reverse each six-arm schedule across machines, rotate it with the wave."""
import os
from pathlib import Path
import sys

from household_meter import measure
from meter_source import check


def order(host,wave):
    seq = "GJFHQL"
    k = (wave*2)%6
    s = seq[k:]+seq[:k]
    return s if host=="rog" else s[::-1]


def main(root,parts,weekly,native,weights,gepa,host,stage):
    check(host in ("rog","pocket") and stage in ("train","serve","cold"),"schedule")
    check(len(os.sched_getaffinity(0))==1,"one logical CPU")
    if stage=="train":
        root.mkdir()
    for wave in range(3):
        for arm in order(host,wave):
            key = str(wave)+arm
            if stage=="train":
                args = ["hh_transfer_train.py",parts,root/key,str(wave),arm,weekly,native,weights,gepa]
            else:
                args = ["hh_transfer_service.py",root,parts,weekly,key,stage]
            measure(root,key,stage,args)


if __name__=="__main__":
    os.umask(0o077)
    main(*map(Path,sys.argv[1:7]),*sys.argv[7:])
