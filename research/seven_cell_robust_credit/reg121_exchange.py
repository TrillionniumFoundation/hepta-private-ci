"""Operator-side command. Keep answer data on this host and record acknowledgements."""
from hashlib import sha256
from pathlib import Path
import json,os,re,shlex,subprocess,sys,tempfile,time
from reg121_freeze import read,sets,confirm
from reg121_source import fetch,split
from reg121_judge import adjudicate
from lineage_source import digest,wire,check


def questions(domain):
    if domain=="pilot":
        return [[(digest(["synthetic",i,j]),0,1,int(i==0)) for j in range(9)] for i in range(2)]
    frame,truth=split(fetch())
    check(confirm(frame)==read("freeze"))
    f=read("frozen")
    def item(j):
        label,uid,_=frame["tasks"][j]
        check(label==domain)
        p,q,*_=f["results"][j]
        return uid,p,q,truth[uid]
    return [[item(i) for i in r["a"]+r["b"]+[r["c"]]] for r in sets(f["results"])[domain]["slots"]]


def run(config):
    key=config["key"]
    host,root=config["peer"]
    routine=config["worker"]
    domain=config["domain"]
    check(re.fullmatch("Sk121[A-Za-z0-9]+",key) and re.fullmatch("[A-Za-z0-9_-]+",host))
    check(Path(root).is_absolute() and ".." not in Path(root).parts)
    panels=questions(domain)
    slots=config["slots"]
    check(len(slots)==len(set(slots)) and all(0<=k<len(panels) for k in slots))
    command=["/usr/bin/python3","-B","-I","-c",routine,key,*map(str,slots)]
    ssh=["/usr/bin/ssh","-T","-x","-a","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
         "-o","ClearAllForwardings=yes","-o","ConnectTimeout=30",host,
         "cd "+shlex.quote(root)+" && "+shlex.join(command)]
    def record(data):
        sys.stdout.buffer.write(wire(data))
        sys.stdout.buffer.flush()
    with tempfile.TemporaryFile() as err:
        t=time.monotonic_ns()
        with subprocess.Popen(ssh,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err) as child:
            def receive(kind):
                line=child.stdout.readline(4096)
                if not line:
                    raise ValueError("peer stopped before "+kind)
                obj=json.loads(line)
                check(line==wire(obj) and obj[0]==kind)
                return obj[1:]
            try:
                name,plan,version=receive("ready")
                check(name==key and plan==slots and version=="c372b70c277eb956569103bcfbb284ba2d1fc4ff240283de72322240c9caa6e5")
                record(["ready",key,domain,slots,version])
                for slot in slots:
                    def transfer(validate):
                        j,question=receive("ask")
                        check(j==slot)
                        data=validate(question)
                        child.stdin.write(wire(data))
                        child.stdin.flush()
                    before=time.monotonic_ns()
                    summary=adjudicate(slot,panels[slot],transfer)
                    j,ack=receive("end")
                    check(j==slot==ack["slot"] and ack["events"]==summary["journal"])
                    record(["panel",summary,digest(ack),time.monotonic_ns()-before])
                check(receive("done")==[key,slots])
                check(child.wait(timeout=45)==0)
                record(["done",key,time.monotonic_ns()-t])
            finally:
                child.stdin.close()
                err.seek(0)
                failures=err.read()
                if failures:
                    record(["stderr",len(failures),sha256(failures).hexdigest()])


if __name__=="__main__":
    os.umask(0o077)
    run(json.load(sys.stdin))
