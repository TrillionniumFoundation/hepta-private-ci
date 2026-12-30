"""A real Xt application. The controller sees only a numeric calculator callback."""
from isolate import check,application,private
from live import Live,ct,I,U,V,W,sig
from reader import LCD,pointer_over
from contextlib import contextmanager
from itertools import permutations

PROFILES=["".join(w) for w in permutations("+-*")]


class Device:
    def __init__(self,p,lcd):
        self.p=p
        self.lcd=lcd
        lib=ct.CDLL("libX11.so.6")
        test=ct.CDLL("libXtst.so.6")
        self.mod=sig(lib,"XKeysymToKeycode",ct.c_ubyte,V,W)(p.d,0xffe1)
        self.key=sig(test,"XTestFakeKeyEvent",I,V,U,I,W)
        check(8<=self.mod<=255,"private Shift")

    def tap(self,k,alternate=False):
        private()
        p=self.p
        check(k=="AC" or (len(k)==1 and k in "0123456789+-*="),"calculator alphabet")
        if alternate:
            check(k in "+-*","modifier only for arithmetic")
            p.check_point(p.keys[k])
            check(self.key(p.d,self.mod,1,0),"temporary modifier")
        try:
            p.press(k)
        finally:
            if alternate:
                check(self.key(p.d,self.mod,0,0),"release")
                p.sync(p.d,0)
        check(pointer_over(p,p.keys[k]),"pointer")
        value=self.lcd.read(p)
        check(k!="AC" or value==0,"clear")
        return value



def probe():
    # Every semantic operator string of length 1..4, plus the selected length-5
    # code in its six physical permutations. A single ordinary calculator process.
    from itertools import product
    keys=["".join(word) for m in range(1,5) for word in product("+-*",repeat=m)]
    keys.extend(p[0]*2+p[1]+p[2]*2 for p in PROFILES)
    with application("+-*") as process:
        p=Live(process)
        try:
            lcd=LCD(p)
            device=Device(p,lcd)
            traces={}
            for sig in keys:
                seq="2"+"".join(k+str(j+3) for j,k in enumerate(sig))+"="
                traces[sig]=[device.tap(k) for k in ["AC",*seq,"AC"]]
            return dict(presses=p.presses,code=lcd.fingerprint,traces=traces)
        finally:
            p.close()


def regression(device):
    from decoder import Cell,calibrate,install
    from goals import GOALS
    runs={}
    for arm in ("direct","hia"):
        cell=Cell(arm)
        def read(k):
            return device.tap(k,k in "+-*")
        code,obs=calibrate(read,False,cell)
        delta=install(cell,code)
        trials=[cell.execute(read,q) for q in GOALS]
        runs[arm]=dict(code=code,delta=delta,witness=obs,
                       calibration=28,task=2*sum(len(t["observations"]) for t in trials),
                       trials=trials,calls=cell.calls+cell.parser.calls)
    return runs


def dynamic(device):
    from decoder import Cell,calibrate,install,challenge
    # pre-test mode, application mode during target action, post-test mode, one read fault
    cases=(
        ("startup",True,True,True,False),
        ("between",False,False,False,False),
        ("after_check",False,True,True,False),
        ("pulse",False,True,False,False),
        ("one_read",True,True,True,True),
    )
    results={}
    for arm in ("cached","short","direct","hia","bracket"):
        cell=Cell("hia" if arm in ("hia","cached","bracket") else "direct")
        cached=None
        records={}
        for name,pre,actual,post,fault in cases:
            observed=[]
            bad=[]
            start=cell.calls+cell.parser.calls
            def sample(state,mutate=False):
                def read(k):
                    v=device.tap(k,state and k in "+-*")
                    if mutate and k=="=":
                        # The actual read channels agreed; damage a single sample in transport.
                        perturb={2:10,32:16}
                        check(v in perturb and not bad,"one replacement")
                        bad.append([v,perturb[v]])
                        v=perturb[v]
                    observed.append([k,v])
                    return v
                return read
            if arm!="cached" or cached is None:
                cached,features=calibrate(sample(pre,fault),arm=="short",cell)
                delta=install(cell,cached) if cached else 0
            else:
                features=[]
                delta=0
            key=screen=confirm=None
            ok=False
            if cached:
                key,screen,ok=challenge(sample(actual),cell)
                if arm=="bracket":
                    confirm,_=calibrate(sample(post),False,cell)
                    ok=ok and cached==confirm
            records[name]=dict(code=cached,confirm=confirm,features=features,key=key,screen=screen,
                               accepted=ok,corruption=bad,edits=delta,observed=observed,
                               left=2*len(observed),calls=cell.calls+cell.parser.calls-start)
        results[arm]=records
    return results


def study():
    records={}
    for i,profile in enumerate(PROFILES):
        with application(profile) as process:
            p=Live(process)
            try:
                if i==0:
                    lcd=LCD(p)
                calibration=p.presses
                d=Device(p,lcd)
                reg=regression(d)
                extra=dynamic(d) if profile=="*-+" else {}
                budget=calibration+sum(t["calibration"]+t["task"] for t in reg.values())
                budget+=sum(x["left"] for v in extra.values() for x in v.values())
                check(budget==p.presses,"total actions")
                records[profile]=dict(reg=reg,extra=extra,calibration=calibration,left=p.presses)
            finally:
                p.close()
    return records
