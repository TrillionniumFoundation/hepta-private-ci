"""Run the client against prior data and boundary cases before using new groups."""
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

from panel_run import HERE,MODES,check,replay,tasks
from episode_fit import GROUPS
from priced_transfer import streams


rng = np.random.default_rng(1492)
g = tasks(rng.integers(-4000,5000,(1200,12)))
exe = Path(sys.argv[1])
print(replay(g,exe)["checks"])
old = json.loads((HERE/"removal_study.json").read_bytes())["groups"]
n = 0
names = dict(first="early",initial="use1",next="use2")
for mode in GROUPS:
    for oid,rows in streams(mode,Path(sys.argv[2])):
        g = np.array([r[:3]+r[-2:] for r in rows],dtype="<i2")[:,None,:]
        result = replay(g,exe)["totals"]
        for k in MODES[:2]:
            for key in ("net","low","exhausted","first","initial","next"):
                check(result[k][names.get(key,key)]==old[mode][oid][k][key],"old values")
        n += 1
print("old files reproduced",n)

check(n==47,"old groups")
prefix = struct.pack("<II",1,1)


def wire(*tokens):
    return prefix+struct.pack("<"+"h"*len(tokens),*tokens)


for payload in (b"",struct.pack("<II",1025,1),wire(1),wire(-1),wire(2),wire(0,1,-1089),
                wire(0,0,961),wire(1,1,-64,2,960),wire(1,1,-64,-1,-1089),
                wire(1,0,0,0,0,0)):
    result=subprocess.run([str(exe)],input=payload,stdout=subprocess.PIPE,check=False)
    check(result.returncode==2,"input shape or domain")
edges=np.array([[-1088,0,960,-1088,960],[960,960,-1088,0,-1088],
                [960,960,960,960,960],[0,960,0,960,-1088],
                [960,-1088,960,-1088,960]],dtype="<i2")
print("edges",replay(np.tile(edges[:,None,:],(32,2,1)),exe)["checks"])
