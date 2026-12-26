"""Dispatch fixed-size reads, with the numerical policy in a separate process."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from cache_service import CURRENT,refresh
from cache_tasks import HERE,encoded,require
from scale_actor import FIT,NAMES
from scale_fit import data


def prepare(source,city,folder):
    groups,total = data(source,city,"C")
    folder.mkdir()
    with (folder/"public").open("xb") as front,(folder/"current").open("xb") as back:
        for i,group in enumerate(groups):
            for v in group:
                front.write(encoded([i,v.stamp,v.x]))
                back.write(CURRENT.pack(v.y))
    (folder/"scope").write_bytes(encoded([city,total]))


def replay(folder,native,out):
    city,total = json.loads((folder/"scope").read_bytes())
    n = 0
    counts = {name:0 for name in NAMES}
    with (folder/"public").open("rb") as visible,(folder/"current").open("rb") as table,\
         out.open("xb") as records,subprocess.Popen(
             [sys.executable,"-B","-S",str(HERE/"scale_actor.py"),str(native),city],
             stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,cwd=HERE) as proc:
        try:
            for index,line in enumerate(visible):
                bucket,stamp,old = json.loads(line)
                print(index,bucket,old,file=proc.stdin,flush=True)
                seq,*reply = proc.stdout.readline().split()
                require(seq==str(index) and set(reply)<={"0","1"},"ordered binary actions")
                values = []
                for name,bit in zip(NAMES,reply,strict=True):
                    if bit=="1":
                        values.append(refresh(table.fileno(),index))
                        counts[name] += 1
                    else:
                        values.append(None)
                records.write(encoded([bucket,stamp,old,values]))
                n += 1
        finally:
            proc.stdin.close()
        require(not proc.stdout.read() and proc.wait()==0,"decision process")
        require(os.fstat(table.fileno()).st_size==CURRENT.size*n,"current file length")
    return dict(city=city,records=n,missing_cache=total-n,paid=counts,width=CURRENT.size,
                fit=FIT,trace=sha256(out.read_bytes()).hexdigest(),calls=2*n)


if __name__=="__main__":
    archive,city,native,folder,out = sys.argv[1:]
    root = Path(folder)
    if not root.exists():
        prepare(Path(archive),city,root)
    print(json.dumps(replay(root,Path(native),Path(out)),sort_keys=True))
