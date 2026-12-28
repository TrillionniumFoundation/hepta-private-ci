"""Actor and evaluator run in separate capped services, linked by the fixed relay."""
import os
from pathlib import Path
import signal
import sys

from lineage_source import check,wire
from reg72_contract import Review,dispatch,demo,ids,responses
from sample_peer_profile import Peer,Runner,TEST,REQUIRED,expired,inspect,scope,usage


class Dual(Runner):
    def result(self,kind):
        markers=("PLAN ","SAMPLE ","ESTIMATE ","FROZEN ","SHADOW ","RECOVERED ")
        for _ in range(100):
            data=self.line()
            check(data)
            line=data.decode().strip()
            if line.startswith(kind+" "):
                return line.split()[1:]
            check(not any(k in line for k in markers))
        raise ValueError("missing frame")

    def proposal(self,stage):
        extra=[]
        if stage=="B":
            k,token,run,plan=self.result("PLAN")
            check(k==self.k)
            extra=[token,run,plan]
        if stage=="C":
            k,token,q,proof=self.result("ESTIMATE")
            check(k==self.k)
            extra=[token,int(q),proof]
        return [*self.predict(stage),extra]

    def finish(self):
        source,a,run,stamp,p,r,c,keep=self.result("FROZEN")
        v,x,y,q,prior,l,h,proof=self.result("SHADOW")
        k,head,choice=self.result("RECOVERED")
        check(k==self.k and keep in ("true","false"))
        tail=[]
        for _ in range(100):
            row=self.line()
            if not row:
                break
            check(not row.strip().startswith((b"PLAN ",b"SAMPLE ",b"ESTIMATE ",b"FROZEN ",
                                              b"SHADOW ",b"RECOVERED ")))
            tail.append(row)
        check(not row and self.proc.wait(timeout=12)==0)
        check(any(b"1 passed; 0 failed" in row for row in tail))
        return [k,[source,int(a),run,stamp,int(p),int(r),int(c),keep=="true"],
                [int(v),int(x),int(y),int(q),int(prior),l,h,proof],head,choice]


def act(peer,batch,command):
    review=Review(batch,peer.read())
    jobs=[]
    signal.signal(signal.SIGALRM,expired)
    signal.alarm(125)
    try:
        for k,a in review.a.items():
            jobs.append(Dual(k,a,peer.root,command))
        for stage in ("B","B2","C"):
            message=[stage,[j.proposal(stage) for j in jobs]]
            inspect(peer,jobs,stage)
            review.request(message)
            peer.send(message)
            data=responses(message,peer.read())
            for j,reply in zip(jobs,data,strict=True):
                j.write(reply)
        peer.send(["done",[j.finish() for j in jobs]])
    finally:
        signal.alarm(0)
        with (peer.root/"profile.end").open("xb") as f:
            f.write(wire({k:(scope()/k).read_text().strip() for k in
                          ("pids.events","pids.peak","memory.peak","cpu.stat")}))
        for j in jobs:
            j.close()


def evaluate(peer,batch,labels):
    assignment=dispatch(batch,labels)
    review=Review(batch,assignment)
    check(peer.read()==["start",batch])
    peer.send(assignment)
    for _ in range(3):
        peer.send(review.request(peer.read(),labels))
    peer.record("verified",review.finish(peer.read(),labels))


def main(role,folder,batch,program):
    check(role in ("actor","scorer"))
    os.umask(0o077)
    limits={k:(scope()/k).read_text().strip() for k in REQUIRED}
    check(limits==REQUIRED and os.sched_getaffinity(0)=={1})
    peer=Peer(folder)
    if role=="scorer":
        if batch>=6:
            labels=demo(batch)
        else:
            from reg72_inputs import panel
            all_rows,receipt=panel(Path.cwd().parent/"observations72")
            check(wire(receipt)==Path("reg72_fetch.json").read_bytes())
            labels={k:all_rows[k] for k in ids(batch)}
    peer.send(["ready",role,batch,limits,usage()])
    if role=="actor":
        check(os.environ.get("HEPTA_PUBLISHED_TEST_PAIR")=="1")
        check(Path(program).is_absolute() and Path(program).is_file())
        act(peer,batch,[program,"--exact",TEST,"--nocapture"])
    else:
        evaluate(peer,batch,labels)
    peer.send(["end",role,batch,usage()])
    peer.trace.close()


if __name__=="__main__":
    main(sys.argv[1],Path(sys.argv[2]),int(sys.argv[3]),sys.argv[4])
