"""Execute each read independently. The actor gets only the public prefix and its state."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from cache_service import CURRENT,refresh
from cache_tasks import HERE,encoded,require,sample
from delayed_actor import NAMES,LOCK,RET,initial,load
from scale_fit import data

FIT = "9b991ef584ac719bce9e2c24a8d6701cfe8847410de3d7e095f97c63c15ed307"


def pin(path):
    return sha256(path.read_bytes()).hexdigest()


def prepare(archive,city,root):
    root.mkdir()
    require(pin(HERE/"scale_fit.json")==FIT,"fit")
    book = json.loads((HERE/"scale_fit.json").read_bytes())[city]
    a,b = (data(archive,city,k)[0] for k in "AB")
    rows = [r for u,v in zip(a,b,strict=True) for r in sample(u,3)+sample(v,5)]
    with (root/"start").open("xb") as out:
        out.write(encoded(initial(book,rows)))
    c,size = data(archive,city,"C")
    queries = sorted(r for group in c for r in group)
    with (root/"visible").open("xb") as visible,(root/"current").open("xb") as hidden:
        for i,(stamp,x,y) in enumerate(queries):
            visible.write(encoded([i,stamp,x]))
            hidden.write(CURRENT.pack(y))
    return len(queries),size


def execute(root,native,retention,n,split,tag,change=False,*,program="delayed_actor.py",names=NAMES,reader=load):
    paid = dict.fromkeys(names,0)
    src = root/"start"
    trace = root/tag
    state = pin(src)
    marks = []
    begin = 0
    with (root/"visible").open("rb") as pub,(root/"current").open("rb") as hidden,trace.open("xb") as out:
        require(os.fstat(hidden.fileno()).st_size==n*CURRENT.size,"truth size")
        for endpoint in split:
            require(begin<endpoint<=n,"order")
            dst = root/f"{tag}.{endpoint}"
            argv = [sys.executable,"-B","-S",HERE/program,native,retention,src,state,dst]
            with subprocess.Popen(argv,cwd=HERE,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as actor:
                try:
                    for i in range(begin,endpoint):
                        line = pub.readline()
                        index,stamp,x = json.loads(line)
                        require(i==index,"index")
                        actor.stdin.write(line)
                        actor.stdin.flush()
                        token,*acts = actor.stdout.readline().decode().split()
                        require(token==sha256(line).hexdigest() and set(acts)<={"0","1"},"response")
                        values = []
                        for name,a in zip(names,acts,strict=True):
                            y = None
                            if a=="1":
                                y = refresh(hidden.fileno(),i)
                                if change and i>=n//2:
                                    y = (y+1)%1000001
                                paid[name] += 1
                            values.append(y)
                        out.write(encoded([stamp,x,values]))
                finally:
                    actor.stdin.close()
                state = actor.stdout.readline().decode().strip()
                require(not actor.stdout.read() and actor.wait()==0,"actor exit")
            v = reader(dst.read_bytes(),state)
            require(v["index"]==endpoint and v["queue"],"live pending")
            marks.append(dict(index=endpoint,state=state,size=dst.stat().st_size,pending=len(v["queue"]),
                              peak=v["peak"],settled=v["settled"],expired=v["expired"]))
            src = dst
            begin = endpoint
        require(begin==n and not pub.read(),"complete")
    return paid,marks,pin(trace)


def play(archive,city,root,native,retention,**kwargs):
    n,hours = prepare(archive,city,root)
    warm,a,first = execute(root,native,retention,n,[n],"continuous",**kwargs)
    cold,b,second = execute(root,native,retention,n,[n//2,n],"resumed",**kwargs)
    require(warm==cold and a[-1]==b[-1] and first==second and
            (root/"continuous").read_bytes()==(root/"resumed").read_bytes(),"replay")
    # Fault control only. Manipulate billed answers, with the visible stream fixed.
    other,c,third = execute(root,native,retention,n,[n],"altered",True,**kwargs)
    require(warm==other and first!=third and c==a,"billing isolation")
    with (root/"continuous").open("rb") as good,(root/"altered").open("rb") as changed:
        for j,(x,y) in enumerate(zip(good,changed,strict=True)):
            old,new = json.loads(x)[2],json.loads(y)[2]
            require(all((v is None and u is None) or
                        (v is not None and u==(v if j<n//2 else (v+1)%1000001))
                        for v,u in zip(old,new,strict=True)),"action drift")
    return dict(requests=n,hours=hours,trace=first,reads=warm,altered=third,checkpoints=b,
                initial=pin(root/"start"),visible=pin(root/"visible"))


if __name__=="__main__":
    os.umask(0o077)
    dc,seoul,native,retention,folder = map(Path,sys.argv[1:])
    folder.mkdir()
    result = dict(delayed=LOCK,retention=RET,fit=FIT)
    for city,archive in [("washington",dc),("seoul",seoul)]:
        result[city] = play(archive,city,folder/city,native,retention)
    print(json.dumps(result,sort_keys=True,indent=2))
