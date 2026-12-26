"""Route refresh actions through fixed-size reads, scoring in a different process."""
from hashlib import sha256
import json
import os
from pathlib import Path
from struct import Struct
import subprocess
import sys

from cache_actor import ARMS,GATE
from cache_tasks import HERE,Task,encoded,ref,require,tasks

CURRENT = Struct(">I")


def prepare(source,folder):
    folder.mkdir()
    groups,_ = tasks(source,"C")
    with (folder/"observations").open("xb") as visible,(folder/"current").open("xb") as data:
        for i,group in enumerate(groups):
            for task in group:
                visible.write(encoded([i,task.stamp,task.x]))
                data.write(CURRENT.pack(task.y))


def refresh(fd,index):
    row = os.pread(fd,CURRENT.size,CURRENT.size*index)
    require(len(row)==CURRENT.size,"missing source response")
    return CURRENT.unpack(row)[0]


def play(folder,out):
    n = 0
    counts = {a:0 for a in ARMS}
    with (folder/"observations").open("rb") as src,(folder/"current").open("rb") as readings,\
         out.open("xb") as dst,subprocess.Popen(
             [sys.executable,"-B","-S",str(HERE/"cache_actor.py")],stdin=subprocess.PIPE,
             stdout=subprocess.PIPE,text=True,cwd=HERE) as actor:
        try:
            for j,line in enumerate(src):
                i,stamp,x = json.loads(line)
                task = ref(Task(stamp,x,None))
                print(i,x,task,file=actor.stdin,flush=True)
                reply,*raw = actor.stdout.readline().split()
                require(reply==task and len(raw)==len(ARMS) and set(raw)<={"0","1"},"response")
                outcomes = []
                for name,code in zip(ARMS,raw,strict=True):
                    if code=="1":
                        v = refresh(readings.fileno(),j)
                        counts[name] += 1
                    else:
                        v = None
                    outcomes.append(v)
                dst.write(encoded([task,outcomes]))
                n += 1
        finally:
            actor.stdin.close()
        require(not actor.stdout.read() and actor.wait()==0,"actor exit")
        require(os.fstat(readings.fileno()).st_size==CURRENT.size*n,"length")
    return dict(tasks=n,width=CURRENT.size,reads=counts,gate=GATE,
                receipt=sha256(out.read_bytes()).hexdigest())


if __name__=="__main__":
    src,folder,out = map(Path,sys.argv[1:])
    if not folder.exists():
        prepare(src,folder)
    print(json.dumps(play(folder,out),sort_keys=True))
