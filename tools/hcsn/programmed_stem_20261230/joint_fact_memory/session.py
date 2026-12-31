import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from driver import *
from cells import Cells,load

class Journal:
    """Internal, single writer, in-memory stack. No foreign state imports."""
    def __init__(self,engine):
        self.engine=engine
        self.state=bytes(560)
        self.failed=False
        self.undo=[]
        self.tokens=[object()]
    def mark(self):
        return len(self.undo),self.tokens[-1]
    def reset(self,mark):
        size,token=mark
        need(type(size)==int and 0<=size<=len(self.undo) and self.tokens[size] is token,"stale mark")
        while len(self.undo)>size:
            self.tokens.pop()
            changed,self.failed=self.undo.pop()
            a=bytearray(self.state)
            for i,old in changed:a[i:i+56]=old
            self.state=bytes(a)
    def step(self,event):
        changed=[]
        if self.failed:
            self.undo.append((changed,self.failed))
            self.tokens.append(object())
            return 0
        raw=pack([event])
        target=ct.create_string_buffer(self.state,568)
        n=self.engine
        code=n.fn(n.w,len(n.w),raw,8,target,568)
        need(code==0,"malformed command")
        new=target.raw[:560]
        output=struct.unpack_from("<Q",target.raw,560)[0]
        for i in range(0,560,56):
            s=self.state[i:i+56]
            if s!=new[i:i+56]:changed.append((i,s))
        self.undo.append((changed,self.failed))
        self.tokens.append(object())
        self.state=new
        self.failed=output==255
        return output

def controlled(driver,w):
    cases={
      "unrelated":[(1,1,1)]+[(1,2,2+(i&1)) for i in range(96)]+[(4,1,0)],
      "overflow":[(1,1,1),(2,1,5),(1,1,2)]+[(1,1,3+(i&1)) for i in range(8)]+[(4,5,2)],
      "repeat":[(1,1,1),(2,1,5),(1,1,2),(1,1,2),(4,5,2)],
      "clash":[(1,1,1),(1,2,1),(2,1,5),(2,2,5),(4,5,0)],
      "wrong_room":[(1,1,1),(2,1,5),(3,1,5),(1,2,3),(2,2,5),(4,5,0)],
      "orphan":[(1,2,1),(3,2,5),(4,5,0)],
      "separate":[(1,1,1),(1,2,2),(4,1,0)],
      "homonym":[(1,1,1),(1,1,2),(4,1,0)],
      "edit":[(1,1,1),(2,1,5),(1,1,2),(3,1,5),(1,1,3),(4,5,0)]
    }
    reports={}
    for name,seq in cases.items():
        raw=pack(seq)
        rows={tag:driver.run(tag,raw)[1] for tag in NAMES}
        a=Journal(driver.hia);b=Cells(w)
        tokens=[];states=[]
        for i,event in enumerate(seq):
            tokens.append(a.mark())
            states.append((a.state,a.failed))
            need(a.step(event)==b.apply(event)==rows["hia"][i])
            need(a.state==b.dump() and a.failed==b.failed)
        dirty=sum(len(x) for x,_ in a.undo)
        need(rows["dictionary"]==rows["attention"] and rows["dictionary8"]==rows["attention8"])
        for i in reversed(range(len(seq))):
            a.reset(tokens[i]);b.rollback(i)
            need((a.state,a.failed)==states[i]==(b.dump(),b.failed))
        reports[name]=dict(answers={k:v[-1] for k,v in rows.items()},conflict=255 in rows["hia"],
                          operations=len(seq),rows_undone=dirty)
    need(reports["unrelated"]["answers"]["hia"]==1 and reports["unrelated"]["answers"]["attention8"]==0)
    need(reports["overflow"]["answers"]["attention"]==1 and reports["overflow"]["answers"]["hia"]==0)
    seq=cases["edit"]
    a=Journal(driver.hia)
    for x in seq[:3]:a.step(x)
    saved=a.mark()
    a.step(seq[3])
    old=a.mark()
    for x in seq[4:]:a.step(x)
    # Deliberately invalid operation: blindly restore only the release's
    # overwritten holder slot while leaving later dependencies untouched.
    stale=bytearray(a.state)
    for i,v in a.undo[3][0]:stale[i:i+56]=v
    need(bytes(stale)[:56*7]==a.state[:56*7])
    a.reset(saved)
    a.step(seq[4])
    try:a.reset(old)
    except ValueError:pass
    else:raise ValueError("stale version accepted")
    corrected=a.step(seq[5])
    fresh=driver.hia.run(seq[:3]+seq[4:])
    need(corrected==fresh[1][-1]==3 and a.state==fresh[0])
    invalid=0
    for cmd in [(4,0,1),(4,4,7),(2,1,4),(1,5,1),(7,1,1)]:
        try:driver.hia.run([seq[0],cmd])
        except ValueError:invalid+=1
    need(invalid==5)
    return dict(cases=reports,invalid=invalid,after_replay=corrected,
                stale_answer=reports["edit"]["answers"]["hia"],stale_mark_refused=True)

if __name__=="__main__":
    w=load()
    with tempfile.TemporaryDirectory(dir=TEMP) as t:
        d=Driver(w,t)
        print(encode(controlled(d,w)))
