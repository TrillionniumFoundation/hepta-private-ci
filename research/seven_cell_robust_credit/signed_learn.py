"""A receipt-only learner. No task outcomes, reference panels or expected routes loaded here."""
from pathlib import Path
import json
import os
import struct
import sys
import tempfile

from quarter_bare import Machine,mapped,check,pin
from sense_prepare import digest

IMAGE="94f450b0ae090ff2c7484d24e8ff455f4dd4da7ad72802bf0435df282a3146ab"
BAD=(1<<64)-1
ROOT=struct.Struct("<8sI32s32s")
ROW=struct.Struct("<BIBBq32s")
BIAS=4352
UNIT=1<<21


class Learner(Machine):
    def __init__(self,old,quarter,signed):
        super().__init__(old,quarter)
        try:
            self.f.update(mapped(signed,IMAGE,"signed",self.fds))
        except Exception:
            self.close()
            raise

    def use(self,name,*args):
        check(len(self.f[name].argtypes)==len(args) and all(0<=x<=BAD for x in args),"ABI")
        result=self.f[name](*args)
        check(result!=BAD,"invalid observation or state")
        self.calls[name]+=1
        return result


def anchor(subject):
    check(0<subject<=24000,"subject")
    return ROOT.pack(b"ADAPT001",subject,bytes.fromhex(IMAGE),bytes.fromhex(digest(Path(__file__))))


class Training:
    def __init__(self,api,subject):
        self.api=api
        self.subject=subject
        self.chain=anchor(subject)
        self.g=0
        self.local=[]
        self.mask=0
        self.score=BIAS
        self.step=0
        self.version=0
        self.route=3

    def advance(self,entry):
        check(len(entry)==ROW.size and self.step<16,"frame size or final")
        version,subject,i,route,raw,prior=ROW.unpack(entry)
        check((version,subject,i,route)==(1,self.subject,self.step,self.route),"wrong input")
        check(prior.hex()==pin(self.chain),"predecessor")
        encoded=self.api.use("signed_reply",raw & BAD,route)
        check((encoded-1088)*UNIT==raw,"quantization")
        if i<4:
            self.g=self.api.use("sense_memory",self.g,encoded)
            self.local.append(self.api.use("sense_memory",0,encoded))
            if i==3:
                self.mask=sum(self.api.use("quarter_buy",self.api.use("quarter_cut",self.g,e,4),1089)<<j
                              for j,e in enumerate(self.local))
        elif i<8:
            self.score+=encoded-1088
        self.step+=1
        word=self.api.use("signed_next",self.step,self.mask,self.score)
        self.version,decision=divmod(word,4)
        check((decision==2)==(self.step==16) and decision<=2,"action")
        self.route=3*decision if decision<2 else None
        self.chain+=entry

    def summary(self):
        return dict(subject=self.subject,steps=self.step,head=pin(self.chain),proposal=self.mask,
                    validated=self.score-BIAS,version=self.version,route=self.route)

    def restore(self,data,steps,head):
        check(self.step==0 and 0<=steps<=16 and len(data)==ROOT.size+steps*ROW.size,"extent")
        check(pin(data)==head and data[:ROOT.size]==self.chain,"witness")
        for pos in range(ROOT.size,len(data),ROW.size):
            self.advance(data[pos:pos+ROW.size])
        check(self.step==steps and data==self.chain,"recovered")


def record(subject,index,action,raw,head):
    return ROW.pack(1,subject,index,action,raw,bytes.fromhex(head))


def path_at(folder,i):
    return folder/f"{i:02d}.checkpoint"


def persist(path,contents):
    # Link complete staged bytes into a create-only slot on the same filesystem.
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        staged=Path(f.name)
        try:
            check(f.write(contents)==len(contents),"write")
            f.flush()
            os.fsync(f.fileno())
            os.link(staged,path)
        finally:
            staged.unlink(missing_ok=True)
    fd=os.open(path.parent,os.O_DIRECTORY|os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def exchange(api,folder,subject,count,head,op,payload):
    check(0<=count<=16,"count")
    model=Training(api,subject)
    expected=set(path_at(folder,j) for j in range(1,count+1))
    existing=set(folder.glob("*.checkpoint"))
    check(existing==expected,"checkpoint ahead or missing")
    history=path_at(folder,count).read_bytes() if count else model.chain
    model.restore(history,count,head)
    if op=="append":
        model.advance(payload)
        persist(path_at(folder,count+1),model.chain)
    else:
        check(op=="read" and not payload,"unknown command")
    return model.summary()


if __name__=="__main__":
    _,old,q,s,folder,subject,count,head,op=sys.argv
    api=Learner(*map(Path,(old,q,s)))
    try:
        data=sys.stdin.buffer.read(ROW.size+1)
        outcome=exchange(api,Path(folder),int(subject),int(count),head,op,data)
        print(json.dumps(dict(state=outcome,calls=dict(api.calls)),sort_keys=True))
    finally:
        api.close()
