"""Offline controller for four public-only, explicitly dispatched workers."""
import json
from pathlib import Path
import sys
import call_worker as w
from verified_graph import validate,ROSTER,HERE,require

NAMES = ["verified","multilingual"]


def start(root):
    _,panels = validate(root)
    items = [[] for _ in w.ROLES]
    agenda = []
    for d,k in enumerate(NAMES):
        p = panels[k].subset(ROSTER[k])
        require(len(p.tasks)==w.N[d] and p.clients==w.IDS[d],"alignment")
        agenda.append([k,p.clients,p.tasks,w.digest(p.responses)])
        for i,v in enumerate(p.responses):
            require(all(y in (0,1) and 0<c<=250 for y,c in v),"record")
            items[i%4].append([d,i,w.enc(w.pack([y*256+c for y,c in v],9))])
    return items,w.digest([w.CODE,agenda])


def jobs(items,epoch,step,last):
    work = []
    for i in w.ROLES:
        inbox = {str(src):msg["mail"][str(i)] for src,msg in enumerate(last)}
        work.append(dict(role=i,step=step,epoch=epoch,rows=items[i],inbox=inbox,code=w.CODE))
    return work


def body(job):
    script = (HERE/"call_worker.py").read_text()
    return script+"\nprint(execute('"+w.enc(w.canonical(job))+"'))\n"


def validate_reply(out,job):
    require(type(out.get("cpu_ns")) is int and out["cpu_ns"]>0,"cpu")
    require({k:v for k,v in out.items() if k!="cpu_ns"}==w.compute(job),"worker replay")


def history(root,folder,stop):
    items,epoch = start(root)
    last = []
    for step in range(stop+1):
        work = jobs(items,epoch,step,last)
        if step==stop:
            return work
        last = []
        for i,job in enumerate(work):
            path = Path(folder)/(w.PHASES[step]+str(i))
            require(path.with_suffix(".py").read_text()==body(job),"request")
            record = path.with_suffix(".json").read_bytes()
            reply = json.loads(record)
            require(record==w.canonical(reply)+b"\n","reply")
            validate_reply(reply,job)
            last.append(reply)


def write(root,folder,phase):
    step = w.PHASES.index(phase)
    work = history(root,folder,step)
    dest = Path(folder)
    dest.mkdir(exist_ok=True,parents=True)
    for i,job in enumerate(work):
        msg = body(job)
        path = dest/(phase+str(i)+".py")
        if path.exists():
            require(path.read_text()==msg,"conflicting prepared job")
        else:
            with path.open("x") as f:
                f.write(msg)
        print(phase,i,len(msg),w.digest(job)[:12])


if __name__=="__main__":
    write(*sys.argv[1:])
