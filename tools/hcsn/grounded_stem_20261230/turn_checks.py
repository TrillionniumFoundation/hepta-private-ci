"""Finite invariants for the role state and 24-hour parser. No dialogue corpus."""
import itertools,json,sys
from fractions import Fraction
from pathlib import Path
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import turn_clock as tm,turn_policy as m


def need(ok,name):
    if not ok:
        raise ValueError(name)


def check():
    for h,minute in itertools.product(range(24),range(60)):
        n=h*60+minute
        a=f"at {h:02d}:{minute:02d}"
        b=f"for {h%12 or 12}:{minute:02d} {'p' if h>=12 else 'a'}.m."
        for text in (a,b):
            out=tm.candidates(text)
            need(len(out)==1 and out[0][0]==n,"hour syntax")
    for t,v in [("at noon",720),("half past eleven at night",1410),("quarter to midnight",1425),
                ("at seven oh five in the morning",425),("quarter past four pm",975)]:
        need(tm.candidates(t)[-1][0]==v,"natural hour "+t)
    for bits in itertools.product(range(2),repeat=8):
        need(m.permits(bits)==all(bits),"commit")
    worst=[Fraction(0)]*3
    rates=[Fraction(a,16) for a in (8,14,11)]
    for bits in itertools.product((0,1),repeat=10):
        state=(0,0,0)
        ideal=[Fraction(0)]*3
        for value in bits:
            state=m.step(state,m.Q*value)
            for j,a in enumerate(rates):
                ideal[j]=a*ideal[j]+(1-a)*value
                need(0<=state[j]<=m.Q and 0<=ideal[j]<=1,"bounded")
                worst[j]=max(worst[j],abs(Fraction(state[j],m.Q)-ideal[j]))
    for j,a in enumerate(rates):
        need(worst[j]<=1/(2*m.Q*(1-a)),"rounding")
    h=[("USER","Wake me at 8:15 AM."),("SYSTEM","Please confirm the alarm at 8:15 am. Is that correct?")]
    confirmed=m.predict(h,"Yes please")
    need(confirmed==dict(intent="set",time="08:15",reply="accept",correct=False,commit=True),"affirmation")
    reply=m.predict(h,"Actually, make it half past seven in the morning")
    need(reply==dict(intent="set",time="07:30",reply="reject",correct=True,commit=False),"correction")
    need(not m.predict(h,"Not yet")["commit"],"hold")
    need(not m.predict([("SYSTEM","Would you like me to add a new alarm?")],"Sure")["commit"],"offer")
    need(not m.predict(h+[("USER","Yes please"),("SYSTEM","Okay, it has been set.")],"Yes")["commit"],"duplicate")
    need(not m.predict([],"Yes please")["commit"],"empty")
    return dict(clock_forms=2880,clock_extras=5,commit_cases=256,memory_histories=1024,
                errors=[str(v) for v in worst],utterance_checks=6)


if __name__=="__main__":
    print(json.dumps(check(),sort_keys=True))
