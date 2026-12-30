"""Only the isolated application launcher sees the environment profile."""
from isolate import check,application
from live import Live
from reader import LCD,pointer_over
from contextlib import contextmanager

PROFILES=("normal","swap","cycle","collision","silent")

@contextmanager
def display(profile):
    with application(profile) as proc:
        p=Live(proc)
        try:
            yield p
        finally:
            p.close()


class Input:
    def __init__(self,p,lcd):
        self.p=p
        self.lcd=lcd
        self.events=[]

    def __call__(self,key):
        check(key in ("AC","+","-","*","=") or (len(key)==1 and key in "0123456789"),"scope")
        self.p.press(key)
        check(pointer_over(self.p,self.p.keys[key]),"pointer escaped")
        v=self.lcd.read(self.p)
        self.events.append([key,v])
        check(key!="AC" or v==0,"clear verification")
        return v


def probe():
    out={}
    for j,profile in enumerate(PROFILES):
        with display(profile) as p:
            if j==0:
                lcd=LCD(p)
            fn=Input(p,lcd)
            fn("AC")
            for k in "2+3=":
                fn(k)
            fn("AC")
            out[profile]=fn.events
    return out



def study():
    from goals import GOALS,ARMS
    from controller import Cell
    out={}
    for i,profile in enumerate(PROFILES):
        with display(profile) as p:
            if i==0:
                lcd=LCD(p)
            calibration=p.presses
            start=lcd.n
            row={}
            for arm in ARMS[::1 if i%2==0 else -1]:
                read=Input(p,lcd)
                cell=Cell(arm)
                trials=[cell.execute(read,q) for q in GOALS]
                check(sum(len(t["observations"]) for t in trials)==len(read.events),"ledger")
                n=len(read.events)
                route=cell.rollback(read)
                row[arm]=dict(trials=trials,edits=cell.edits,probes=cell.probes,
                              rollback=route,rollback_observations=read.events[n:],
                              calls=cell.parser.calls+cell.calls,
                              reads=n,total=len(read.events))
            check(lcd.n-start==sum(a["total"] for a in row.values()),"read count")
            check(p.presses==calibration+2*(lcd.n-start),"cost")
            out[profile]=dict(arms=row,presses=p.presses,calibration=calibration,code=lcd.fingerprint)
    return out
