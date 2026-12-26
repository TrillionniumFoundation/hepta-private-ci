"""Run all frozen cuts using the same HIA call and charge every actual refresh."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from band_fit import MAX,ORDER
from cache_service import refresh
from cache_tasks import HERE,encoded,require
from quarter_bare import mapped
from scale_service import prepare
from sensor_routes import LOCK

FIT = "0230bc74e9003f47a8b11878b5d5d0208d156da9e1c5bb2227771ee72f68cf14"


def actor(native,city):
    data = (HERE/"band_fit.json").read_bytes()
    require(sha256(data).hexdigest()==FIT,"fit")
    matrix = [[row["thresholds"][n]+1 for n in ORDER] for row in json.loads(data)[city]["slots"]]
    require(all(0<=v<=MAX+1 for row in matrix for v in row),"thresholds")
    fds = []
    try:
        bit = mapped(native,LOCK,"sensor",fds)["sensor_bit"]
        for line in sys.stdin:
            index,i,x = map(int,line.split())
            require(0<=x<=MAX and 0<=i<8,"request")
            print(index,*(bit(x+1,t,0) for t in matrix[i]),flush=True)
    finally:
        while fds:
            os.close(fds.pop())


def run(folder,native,city,dst):
    paid = Counter()
    n = 0
    with (folder/"public").open("rb") as obs,(folder/"current").open("rb") as data,\
         dst.open("xb") as record,subprocess.Popen(
             [sys.executable,"-B","-S",str(HERE/"band_service.py"),native,city],
             cwd=HERE,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as peer:
        try:
            for j,line in enumerate(obs):
                g,stamp,x = json.loads(line)
                print(j,g,x,flush=True,file=peer.stdin)
                k,*answers = peer.stdout.readline().split()
                require(k==str(j) and set(answers)<={"0","1"},"ordered responses")
                row = []
                for name,answer in zip(ORDER,answers,strict=True):
                    paid[name] += int(answer)
                    row.append(refresh(data.fileno(),j) if answer=="1" else None)
                record.write(encoded([g,stamp,x,row]))
                n += 1
        finally:
            peer.stdin.close()
        require(not peer.stdout.read() and peer.wait()==0,"actor exit")
        require(os.fstat(data.fileno()).st_size==n*4,"source length")
    return dict(reads=paid,n=n,trace=sha256(dst.read_bytes()).hexdigest(),
                native=n*len(ORDER),bytes=4*sum(paid.values()))


def serve(dc,seoul,native,work):
    work.mkdir()
    out = {}
    for city,src in (("washington",dc),("seoul",seoul)):
        folder = work/city
        prepare(src,city,folder)
        a,b = (folder/name for name in ("online","cold"))
        result = run(folder,native,city,a)
        require(result==run(folder,native,city,b) and a.read_bytes()==b.read_bytes(),"restart")
        out[city] = result
    return dict(plan=FIT,kernel=LOCK,runs=out,cold=True)


if __name__=="__main__":
    os.umask(0o077)
    if len(sys.argv)==3:
        actor(Path(sys.argv[1]),sys.argv[2])
    else:
        print(json.dumps(serve(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
