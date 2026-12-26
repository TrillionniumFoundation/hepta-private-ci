"""Run the existing signed-panel protocol with the full pinned distribution on both sides."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from quarter_live import service
from signed_host import Panel
from signed_learn import exchange,ROW
from sense_prepare import HERE,digest,check,put,dump,pin
from stack_live import Stack

LOCK="5adf73a2611361b260066675cefad04826193ca10fee22f9d021ed6a4a933502"
EXPECTED="a22a19952207771b2f2c1748c7e187c3effffd1b7d2c2311422861fe2ddf7a22"
PINS={"signed_host.py":"264b4d94113a41d626b5559e7ea4d456e715dbbf209b391df7cfd315dc2c1a4d",
      "pair_peer.py":"cc584b79690e92cd5b4d45b35182fdf823b41a6576ffe70d73385326b5c48312",
      "stack_live.py":"9c73a90cca3aad73f37521252f132b29596d2beae0cd21e21b4848b1efbb3ad9"}


def descriptor():
    path=HERE/"stack_lock.json"
    check(digest(path)==LOCK and all(digest(HERE/n)==d for n,d in PINS.items()),"package inputs")
    return json.loads(path.read_bytes())


def worker(folder,base,subject,count,head,op):
    api=Stack(Path(folder))
    try:
        check(api.inventory==descriptor(),"admission")
        data=sys.stdin.buffer.read(ROW.size+1)
        outcome=exchange(api,Path(base),int(subject),int(count),head,op,data)
        print(json.dumps(dict(state=outcome,calls=dict(api.calls),images=api.inventory),sort_keys=True))
    finally:
        api.close()


class Trial(Panel):
    def call(self,subject,count,head,payload=b""):
        root=self.folder/str(subject)
        op="append" if payload else "read"
        if count==0 and not payload:
            root.mkdir(mode=0o700)
        command=[sys.executable,"-B","-E","-s","-S",HERE/"stack_host.py","worker",self.libs,root,
                 str(subject),str(count),head,op]
        run=subprocess.run(command,input=payload,cwd=root,stdout=subprocess.PIPE,timeout=4,check=True)
        info=json.loads(run.stdout)
        check(info["images"]==self.api.inventory,"cold loader drift")
        self.invocations[op]+=1
        self.replayed.update(info["calls"])
        s=info["state"]
        check(s["subject"]==subject and s["steps"]==count+int(bool(payload)),"returned clock")
        if not payload:
            check(s["head"]==head,"returned witness")
        return s


def run(folder,sample,out,*extra):
    api=Stack(folder)
    try:
        check(api.inventory==descriptor(),"supervisor admission")
        with tempfile.TemporaryDirectory(prefix="full-") as work:
            panel=Trial(api,folder,sample,Path(work))
            if extra:
                (crate,)=extra
                service(panel,crate)
            else:
                for _ in range(128):
                    panel.exchange(None)
            result=panel.result()
            expected=(HERE/"signed_expected.json").read_bytes()
            check(pin(expected)==EXPECTED and dump(result)==expected,"three-library reference replay")
            receipts=1+sum(panel.invocations.values())
            outcome=dict(images=api.inventory,admissions=receipts,measure=pin(dump(result)),
                         scorer=result["scorer"],learner=result["learner"],trace=result["trace"],
                         processes=result["processes"],source=digest(Path(__file__)),pins=PINS)
            put(out,dump(dict(result=outcome,accepted=panel.accepted,agentd=bool(extra),production=False,authority=False)))
    finally:
        api.close()


if __name__=="__main__":
    if sys.argv[1]=="worker":
        worker(*sys.argv[2:])
    else:
        run(*(Path(p).resolve() for p in sys.argv[1:]))
