"""Independent scalar replay of constant maps and certificates, standard library only."""
from pathlib import Path
from struct import Struct
from hashlib import sha256
import sys,json

D=Path(__file__).resolve().parent
def check(ok):
    if not ok:raise ValueError("inconsistent certificate")
def load(name):
    return json.loads((D/(name+".json")).read_text())
s=Struct("<f")
def f32(x):
    return s.unpack(s.pack(x))[0]

def audit(key,main,frontier):
    rec=frontier[key]
    if key=="bounded":
        ex=load("BOUNDED")
        (w,c),eq,steps=ex["maps"],ex["eq"],1
        r=117/256
    else:
        ex=main[key]
        w,c,eq,steps=ex["w"],ex["c"],ex["profile"]["eq"],ex["profile"]["steps"]
        r=7/16 if key.startswith("robust") else 1/3
    check(all(q>0 for q in w+c))
    def advance(a,bit):
        for j in range(steps):a=f32(f32(w[bit]*a)+c[bit])
        return a
    def decode(a,h):
        z=f32(f32(a-eq[0])/f32(eq[1]-eq[0]))
        word=0
        for i in range(h):
            bit=int(z>.5)
            word=word*2+bit
            if r==1/3:z=f32(f32(3*z)-2*bit)
            else:z=f32(f32(z-(1-r)*bit)/r)
        return word
    def trace(seq):
        a=.5
        for bit in seq:a=advance(a,bit)
        return a
    collision=rec["first_equal_ready"]
    left,right=collision["left"],collision["right"]
    h=collision["h"]
    check(len(left)==len(right) and left[-h:]!=right[-h:] and trace(left)==trace(right)==collision["ready"])
    ages=len(left)-h
    lo=trace([0]*ages);hi=trace([1]*ages)
    check(lo<=.5<=hi and lo==advance(lo,0) and hi==advance(hi,1))
    check(lo<=advance(lo,1) and advance(hi,0)<=hi)
    low=[lo];high=[hi]
    for dep in range(1,h+1):
        low=[advance(a,bit) for bit in (0,1) for a in low]
        high=[advance(a,bit) for bit in (0,1) for a in high]
        if dep<h:
            gap=min(a-b for a,b in zip(low[1:],high[:-1]))
            check(gap==rec["proof"][dep-1]["gap"] and gap>0)
        else:
            check(sum(a==b for a,b in zip(low[1:],high[:-1]))==collision["total_equal_pairs"])
        if dep==8:
            unsafe=sum(decode(a,8)!=i or decode(b,8)!=i for i,(a,b) in enumerate(zip(low,high)))
            check(unsafe==rec["proof"][7]["default_unsafe"])
            for test in ex.get("minimum_terminal",[]):
                i=test["word"]
                check(test["start"]==(low,high)[test["side"]][i])
                check(abs(test["start"]-test["altered"])==test["first_bad"])
                check(decode(test["altered"],8)==test["wrong"]!=i)
    fail=(ex["failure"] if key=="bounded" else ex["first_fail"])
    check(trace(fail["inputs"])==fail["ready"])
    check(decode(fail["ready"],fail["h"])==fail["observed"]!=fail["expected"])
    return dict(frontier=h-1,default=fail["h"]-1,unsafe8=unsafe,verified_endpoints=2*(2**(h+1)-2))

def run():
    main=load("EXHAUST")["profiles"]
    frontier=load("FRONTIER")
    return {k:audit(k,main,frontier) for k in sorted(frontier)}

if __name__=="__main__":
    if len(sys.argv)==1:
        entries=(D/"REVIEW.sha256").read_text().splitlines()
        for line in entries:
            h,name=line.split()
            target=D/name
            check(target.parent==D and not target.is_symlink() and sha256(target.read_bytes()).hexdigest()==h)
        check(load("AUDIT")==run())
        print("ok",len(entries))
    else:
        check(sys.argv[1:]==["--scalar"])
        print(json.dumps(run(),sort_keys=True,separators=(",",":"),allow_nan=False))
