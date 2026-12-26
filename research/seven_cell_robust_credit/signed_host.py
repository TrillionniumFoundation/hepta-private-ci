"""Run a fresh numerical reader for every step and a separate learner for each readback."""
from collections import Counter
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from quarter_live import service,take,PACKET
from quarter_bare import Machine,loss
from sense_prepare import dump,check,digest,pin,put,HERE
from signed_learn import record,anchor,UNIT

PANEL="05d9b7178fa88555191d2e61cb910e0fb0a2a0f3d36f2355ef26895bd2036f17"
SOURCES={
    "signed_learn.py":"0d1fb57b046a2e363428bca3d5eecd46ae92350c9b364c0088070cabca249e3c",
    "quarter_bare.py":"d194d1026169556e87f853a6b8f1fa5fc57481ca1062ef953a6d806f89ff59c4",
    "quarter_live.py":"4eeb6889f6a497695a6aeac42e9e33242792b204f3850a746976f2236297321d",
    "sense_prepare.py":"ba6d1ce7cad9fc3922f74cd81941945da0bce6f43f61b5a653728eb360f4474f",
}


class Panel:
    def __init__(self,api,libs,private,folder):
        check(all(digest(HERE/name)==v for name,v in SOURCES.items()),"control program")
        check(digest(HERE/"signed_panel.json")==PANEL,"sample identity")
        lock=json.loads((HERE/"signed_panel.json").read_bytes())
        check(digest(private)==lock["sample"],"public observation subset")
        self.cases=json.loads(private.read_bytes())
        self.folder=folder
        self.api=api
        self.libs=libs
        self.heads={}
        self.actions=[]
        self.scores=[]
        self.transcript=bytearray()
        self.accepted=0
        self.invocations=Counter()
        self.replayed=Counter()

    def call(self,subject,count,head,payload=b""):
        root=self.folder/str(subject)
        op="append" if payload else "read"
        if count==0 and not payload:
            root.mkdir(mode=0o700)
        command=[sys.executable,"-B","-E","-s","-S",HERE/"signed_learn.py",*self.libs,root,
                 str(subject),str(count),head,op]
        result=subprocess.run(command,input=payload,cwd=root,stdout=subprocess.PIPE,timeout=4,check=True)
        info=json.loads(result.stdout)
        self.invocations[op]+=1
        self.replayed.update(info["calls"])
        s=info["state"]
        check(s["subject"]==subject and s["steps"]==count+int(bool(payload)),"returned clock")
        if not payload:
            check(s["head"]==head,"returned witness")
        return s

    def exchange(self,conn):
        i=len(self.scores)
        case,j=divmod(i,16)
        subject=self.cases[case]["id"]
        if conn is not None:
            check(take(conn,2)==bytes([1,i]),"new observation")
        current=self.heads.get(subject)
        prev=current["head"] if current else pin(anchor(subject))
        restored=self.call(subject,j,prev)
        if current:
            check(current==restored,"restart")
        route=restored["route"]
        check(route in (0,3),"route")
        if conn is not None:
            conn.sendall(bytes([i,route]))
            check(take(conn,3)==bytes([2,i,route]),"actual response")
        # Only this supervisor knows the data and measures the result.
        x=self.cases[case]["values"]
        t=j+5+int(j>=4)+int(j>=8)
        den=sum((b-a)**2 for b,a in zip(x[1:5],x[:4],strict=True)) or 4000000000000
        parcel=struct.pack("<q",x[t]) if route==3 else None
        answer=self.api.action(x[t-1],parcel)
        check(answer==x[t-int(route==0)],"delivered value")
        old=x[t+1]-x[t-1]
        new=x[t+1]-answer
        scale=(1024,den)
        n=8*int(route==3)
        score=self.api.receipt(loss(old,scale),loss(new,scale),route,n)
        frame=PACKET.pack(i,route,n,1,den.to_bytes(16,"little"),old,new,score)
        if conn is not None:
            conn.sendall(frame)
            check(take(conn,2)==bytes([3,i]),"confirmed index")
            received=struct.unpack("<q",take(conn,8))[0]
            check(not conn.recv(1) and received==score*UNIT,"signed Q32 readback")
        else:
            received=score*UNIT
        # This append and all subsequent reads depend on the ledger value, not the expectation.
        raw=record(subject,j,route,received,prev)
        state=self.call(subject,j,prev,raw)
        self.heads[subject]=state
        if j==15:
            final=self.call(subject,16,state["head"])
            check(state==final and final["route"] is None,"cold terminal")
        self.transcript+=frame+raw
        self.actions.append(int(route==3))
        self.scores.append(received//UNIT)
        if conn is not None:
            conn.sendall(bytes([i,route]))
            self.accepted+=1

    def result(self):
        check(len(self.scores)==128 and len(self.heads)==8,"complete")
        check(self.invocations==dict(read=136,append=128),"cold read counts")
        report=json.loads((HERE/"signed_panel.json").read_bytes())
        summaries=[]
        total=Counter()
        for group,ref in enumerate(report["records"]):
            i=16*group
            subject=self.cases[group]["id"]
            o=self.actions[i:i+16]
            v=self.scores[i:i+16]
            encoded=struct.pack("<I16B16h",subject,*o,*v)
            check(ref["expected"]==pin(encoded),"independent integer record")
            summary=self.heads[subject]
            check(summary["version"]==(summary["proposal"] if sum(v[4:8])>0 else 0),"selection")
            check(summary["validated"]==ref["B"],"validation")
            summaries.append(summary)
            for tag,l,r in (("A",0,4),("B",4,8),("C",8,16)):
                total[tag+"_reads"]+=sum(o[l:r])
                total[tag+"_net"]+=sum(v[l:r])
        check(all(report["subset"][k]==n for k,n in total.items()),"total")
        check(sum(s["version"]!=0 for s in summaries)==4,"four adoptions")
        return dict(records=summaries,counts=dict(total),trace=pin(self.transcript),inputs=PANEL,
                    scorer=dict(self.api.calls),processes=dict(self.invocations),learner=dict(self.replayed),
                    size=len(self.transcript),source=digest(Path(__file__)),pins=SOURCES)


def run(old,q,s,private,out,*more):
    api=Machine(old,q)
    try:
        with tempfile.TemporaryDirectory(prefix="steps-") as d:
            panel=Panel(api,(old,q,s),private,Path(d))
            if more:
                crate,expected=more
                service(panel,crate)
                result=panel.result()
                check(dump(result)==expected.read_bytes(),"host replay")
                put(out,dump(dict(measurement=result,accepted=panel.accepted,authority=False,production=False)))
            else:
                for _ in range(128):
                    panel.exchange(None)
                put(out,dump(panel.result()))
    finally:
        api.close()


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
