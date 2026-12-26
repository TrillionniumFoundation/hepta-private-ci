"""No same-window deployment, freeze at the first hit, and validate inactive paths."""
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
from watch_run import FAMILY,UNIT,check,launch,summarize


def probes(exe):
    positive = [960]*5
    negative = [960,960,-1088,960,-1088]
    amount = UNIT
    horizon = 0
    while amount<FAMILY:
        amount = amount*(4096+1920)//4096
        horizon += 1
    features = []
    for ticks in (horizon-1,horizon,horizon+1):
        g = np.array([positive]*ticks,dtype=np.int16)[:,None,:]
        result = summarize(g,exe)
        features.append([ticks,result["entry"]["admit"],result["entry"]["last"],result["arms"]["admit"]["uses"]])
    check(features==[[horizon-1,0,0,0],[horizon,1,1,0],[horizon+1,1,0,2]],"one-window delay")
    flip = np.array([positive]*horizon+[negative]*16,dtype=np.int16)[:,None,:]
    end,_ = launch(exe,flip)
    check(end[0,0]==-3264 and end[0,8]==3 and end[0,16]==horizon,"future mismatch")
    g = np.array([negative]*256,dtype=np.int16)[:,None,:]
    check(summarize(g,exe)["entry"]["none"]==1,"negative")
    rng = np.random.default_rng(10093)
    g = rng.choice(np.array([-1088,-1,0,1,960],dtype=np.int16),size=(96,127,5))
    state,wire = launch(exe,g)
    check((state[:,-7]<=7).all(),"arms")
    for payload in (b"",struct.pack("<II",1,0),struct.pack("<IIh",1,1,2)):
        proc = subprocess.run([str(exe)],input=payload,stdout=subprocess.PIPE,check=False)
        check(proc.returncode==2,"invalid protocol")
    return dict(boundary=features,negative_length=256,shift=flip.shape[0],
                shift_net=int(end[0,0]),random_wire=wire,random_steps=96*127,invalid=3)


if __name__=="__main__":
    print(json.dumps(probes(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
