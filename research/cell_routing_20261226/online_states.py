"""Restore the merged HIA states by native training. Keep raw weights local."""
import json
from pathlib import Path
from struct import pack
import sys
from histogram_link import source
from histogram_worker import IMAGE,SEEDS,sha,model
from histogram_run import train
from context_histogram import Histogram,NativeHistogram,pack_counts
from block_trial import language_task
from massive_panel import body,require


def build(panel,image,root,file):
    require(sha(image.read_bytes())==IMAGE,"image")
    src=source(panel)
    history=json.loads((root/"histogram_mix.json").read_bytes())
    require([r["seed"] for r in history]==list(SEEDS),"sequence")
    kernel=NativeHistogram(str(image))
    log=[]
    with file.open("xb") as f:
        for i,item in zip(SEEDS,history,strict=True):
            task=language_task(i,96,src)
            require(pack("<672d",*task.w)==model(i),"start")
            state=train(task,pack_counts(28,task.lessons),Histogram,kernel)
            w,h,ns=state[-1]
            b=pack("<672d",*w)
            require(sha(b)==h==item["merged"],"end")
            f.write(b)
            print(i,h,flush=True)
            log.append(dict(seed=i,final=h,initial=sha(model(i)),rounds=[r[1] for r in state]))
    return dict(records=log,weights=sha(file.read_bytes()))


if __name__=="__main__":
    panel,image,root,file=map(Path,sys.argv[1:])
    Path("online_states.json").write_bytes(body(build(panel,image,root,file))+b"\n")
