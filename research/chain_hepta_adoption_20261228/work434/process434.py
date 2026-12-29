"""Verify the same lifecycle with each cooperative holder in a separate interpreter."""
from argparse import ArgumentParser
from base64 import b64encode,b64decode
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import runpy
from subprocess import PIPE,Popen
import sys

P=Path(__file__).resolve().parent
v=runpy.run_path(str(P/"verify434.py"))
check=v["check"]


def b64(b):
    return b64encode(b).decode()


def fingerprint(d):
    return sha256(json.dumps(d,sort_keys=True,separators=(",",":")).encode()).hexdigest()


class Proxy:
    def __init__(self,peer,codec_path,log):
        self.peer,self.codec,self.log=peer,codec_path,log
        self.seed=[]
        self.packages={}
        self.p=None
        self.resume()

    def resume(self):
        self.p=Popen([sys.executable,"-ISBO",str(P/"holder434.py"),str(self.peer),str(self.codec)],
                     stdin=PIPE,stdout=PIPE)
        self.log.append(dict(peer=self.peer,operations={}))
        self.entry=self.log[-1]
        for index,part in self.seed:
            self._install(index,part)

    def suspend(self):
        if self.p is None:
            return
        self.p.stdin.close()
        self.entry["returncode"]=self.p.wait(timeout=10)
        self.p.stdout.close()
        self.p=None
        check(self.entry["returncode"]==0,"normal holder exit")

    def send(self,op,**kwargs):
        request=json.dumps(dict(op=op,**kwargs),sort_keys=True,separators=(",",":")).encode()+b"\n"
        self.p.stdin.write(request)
        self.p.stdin.flush()
        response=self.p.stdout.readline()
        check(response.endswith(b"\n"),"complete holder reply")
        bucket=self.entry["operations"].setdefault(op,dict(count=0,request_B=0,reply_B=0))
        bucket["count"]+=1
        bucket["request_B"]+=len(request)
        bucket["reply_B"]+=len(response)
        return json.loads(response)

    def _install(self,index,part):
        out=self.send("install",index=b64(index),package=b64(part))
        check(out["peer"]==self.peer and out["directory"]==v["sha"](index) and
              out["package"]==v["sha"](part)==v["PACKS"][out["role"]],"holder load")
        return out["role"]

    def install(self,index,part):
        role=self._install(index,part)
        self.seed.append((index,part))
        self.packages[sha256(index).digest(),role]=None
        return role

    def offer(self,owner,root,role,sequence,ticks):
        check(owner==self.peer,"logical owner")
        out=self.send("offer",directory=root.hex(),role=role,sequence=sequence,ticks=ticks)
        return v["service"]["Entry"].parse(b64decode(out["wire"],validate=True))

    def handle(self,now,request):
        out=self.send("call",time=now,wire=b64(request))
        return b64decode(out["wire"],validate=True)


def aggregate(log):
    sums={}
    for entry in log:
        check(entry["returncode"]==0,"exit")
        for k,d in entry["operations"].items():
            current=sums.setdefault(k,{a:0 for a in d})
            for name,value in d.items():
                current[name]+=value
    return sums


def main():
    parser=ArgumentParser()
    parser.add_argument("source",type=Path,nargs="?",default=P.parent/"work419")
    args=parser.parse_args()
    fixture=v["source"](args.source,None)
    expected=json.loads((P/"results434.json").read_bytes())["leases"]
    log=[]
    with ExitStack() as stack:
        def factory(_,peer):
            obj=Proxy(peer,args.source/"stripe412.py",log)
            stack.callback(obj.suspend)
            return obj
        tr=v["Trial"](fixture,factory)
        result=v["windows"](tr)
    out=json.loads(json.dumps(result))
    check(len(log)==5 and [i["peer"] for i in log]==[10,20,30,15,20],"physical restarts")
    check(all(out[k]==expected[k] for k in
              ("transfer_order","after_expiry","later","release_keys","repaired_role","repaired_package")),
          "same version and role handling")
    check(len(out["rpc_rows"])==len(expected["rpc_rows"]),"same count")
    changed=[]
    for i,(a,b) in enumerate(zip(out["rpc_rows"],expected["rpc_rows"])):
        if a!=b:
            check(a[:5]==b[:5] and a[6:]==b[6:] and a[0:1]==[13] and
                  a[2:4]==[20,"HLQ1"] and a[5]<b[5],"only forgotten leases")
            changed.append(dict(index=i,prior_reply_B=b[5],cold_reply_B=a[5]))
    delta=sum(x["prior_reply_B"]-x["cold_reply_B"] for x in changed)
    check(out["total"]["delivered_B"]+delta==expected["total"]["delivered_B"],"rejoin")
    print(json.dumps(dict(holder_processes=log,pipes=aggregate(log),application=out["total"],
                          base_sha256=v["sha"]((P/"results434.json").read_bytes()),
                          different_lookup_rows=changed,logical_rows_sha256=fingerprint(out["rpc_rows"]),
                          same_routes=True,regenerated_package=out["repaired_package"]),
                     indent=2,sort_keys=True))


if __name__=="__main__":
    main()
