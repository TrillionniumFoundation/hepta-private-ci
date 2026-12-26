"""Every between-record interruption of a 16-subject batch, plus local publication boundaries."""
from collections import Counter
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from signed_learn import check,pin,path_at,ROW,UNIT
from sense_prepare import HERE,digest,dump,put
from stack_host import descriptor
from stack_live import Stack
from stack_load import generate,SIZE
from stack_resume import Confirmed,settle

CRASH=71


def claims():
    for k in range(1,SIZE+1):
        prefix,_,goal=generate(k)
        claim=Confirmed(k,7,pin(prefix[6]),prefix[7][-ROW.size:])
        yield claim,prefix,goal


def seed(base):
    base.mkdir(mode=0o700)
    for claim,history,_ in claims():
        d=base/str(claim.subject)
        d.mkdir(mode=0o700)
        for step,frame in enumerate(history[:7],1):
            put(path_at(d,step),frame)


def preflight(folder):
    api=Stack(folder)
    check(api.inventory==descriptor(),"distribution")
    return api


def play(folder,base,cut):
    api=preflight(folder)
    try:
        events=[]
        for j,(claim,expected,state) in enumerate(claims()):
            if j==cut:
                os._exit(CRASH)
            outcome,actual=settle(api,base/str(claim.subject),claim)
            check(actual==state,"replay state")
            events.append(outcome)
        if cut==SIZE:
            os._exit(CRASH)
        check(cut==-1,"normal completion")
        print(json.dumps(events))
    finally:
        api.close()


def snapshot(d):
    return [(p.name,p.stat().st_ino,p.stat().st_mtime_ns,digest(p)) for p in sorted(d.glob("*.checkpoint"))]


def verify(base,n):
    for i,(_,expected,_) in enumerate(claims()):
        slot=base/str(i+1)
        extent=7+int(i<n)
        check(len(snapshot(slot))==extent,"prefix size")
        for j in range(extent):
            check(path_at(slot,j+1).read_bytes()==expected[j],"prefix exact")
    return [snapshot(base/str(i+1)) for i in range(SIZE)]


def interruptions(folder,base):
    command=[sys.executable,"-B","-E","-s","-S",HERE/"stack_cut.py","play",folder,base]
    records=[]
    def restart():
        return json.loads(subprocess.check_output(command+["-1"],timeout=20))
    for cut in range(SIZE+1):
        work=base/str(cut)
        seed(work)
        command[-1]=work
        check(subprocess.run(command+[str(cut)],timeout=20).returncode==CRASH,"process interrupted")
        before=verify(work,cut)
        first=restart()
        after=verify(work,SIZE)
        check(first==["read"]*cut+["append"]*(SIZE-cut),"resolve only missing slots")
        for i,v in enumerate(before):
            check(after[i][:len(v)]==v,"preserve old record identity")
        second=restart()
        check(second==["read"]*SIZE and verify(work,SIZE)==after,"cold idempotence")
        records.append(dict(cut=cut,already=first.count("read"),committed=first.count("append"),
                            repeated=second.count("read")))
    return records


def boundaries(api,work):
    seed(work)
    stats=Counter()
    def refused(d,claim,reason):
        prior=snapshot(d)
        try:
            settle(api,d,claim)
        except ValueError:
            check(snapshot(d)==prior,"unchanged refusal")
            stats[reason]+=1
            return
        raise ValueError("unexpected resolution "+reason)
    for c,history,state in claims():
        root=work/str(c.subject)
        refused(root,None,"unknown")
        refused(root,replace(c,previous="0"*64),"old_witness")
        refused(root,replace(c,value=c.value[:-1]),"incomplete")
        refused(root,replace(c,subject=100+c.subject),"wrong_subject")
        slot=path_at(root,8)
        old=path_at(root,2)
        saved=old.read_bytes()
        old.write_bytes(saved[:-1])
        refused(root,c,"earlier_damage")
        old.write_bytes(saved)
        # Write a staged, synced frame, then test both sides of the create-only hard link.
        staged=root/"temporary"
        with staged.open("xb") as f:
            f.write(history[7])
            f.flush()
            os.fsync(f.fileno())
        if c.subject%2:
            os.link(staged,slot)
        status,out=settle(api,root,c)
        check(status==("read" if c.subject%2 else "append") and state==out,"link cut")
        stats["before_directory_sync" if c.subject%2 else "before_link"]+=1
        staged.unlink()
        refused(root,replace(c,value=c.value[:-1]+bytes([c.value[-1]^1])),"frame_previous")
        if c.subject%4!=3:
            values=list(ROW.unpack(c.value))
            values[4]+=UNIT
            refused(root,replace(c,value=ROW.pack(*values)),"different_valid_amount")
        slot.write_bytes(history[7][:-1])
        refused(root,c,"torn_publication")
        slot.write_bytes(history[7])
        put(path_at(root,9),history[7])
        refused(root,c,"advanced")
    return dict(stats)


def run(folder,cwd):
    with tempfile.TemporaryDirectory(dir=cwd) as tmp:
        d=Path(tmp)
        cuts=interruptions(folder,d)
        api=preflight(folder)
        try:
            faults=boundaries(api,d/"extra")
            return dict(cases=cuts,edges=faults,full=SIZE*len(cuts),cold_processes=3*len(cuts),
                        admission=api.inventory["lock"],final=pin(dump([item[2] for item in claims()])),
                        code={k:digest(HERE/k) for k in ("stack_cut.py","stack_resume.py","stack_load.py")})
        finally:
            api.close()


if __name__=="__main__":
    op,module,tmp=sys.argv[1:4]
    if op=="play":
        play(Path(module),Path(tmp),int(sys.argv[4]))
    else:
        check(op=="run","mode")
        print(json.dumps(run(Path(module),Path(tmp)),sort_keys=True,indent=2))
