"""Post-run API consistency checks on procedurally drawn marks alone."""
import numpy as np
from front import check
from ears import decision,voice,synthesize
from screen import Paired,Screened,admit
from strokes import entries


def run():
    # Every centreline with the first width and middle slant.
    raw=Paired()
    screen=Screened()
    audio=[synthesize(i) for i in range(10)]
    checks=0
    accepted=0
    for name,mark in list(entries())[1::6]:
        x=np.rint(6*mark).clip(0,6).astype('u1')
        v=decision(raw.layer.predict([x])['signed'][0])
        n=int(name)
        for w in (audio[n],audio[(n+3)%10],None):
            a=voice(raw.ear.batch([w])[0])
            expected=v if v>=0 and v==a else None
            for engine,ok in ((raw,True),(screen,admit(x))):
                expected_digit=expected if ok else None
                out=engine.read(x,w)
                check(out==dict(status='hypothesis' if expected_digit is not None else 'repeat',
                                digit=expected_digit,authority='DENY_ALL',external_actions=0,completed=False))
                checks+=1
                accepted+=int(expected_digit is not None)
    check(raw.read(None,audio[0])['digit'] is None and
          screen.read(np.zeros((16,15),'u1'),audio[9])['digit'] is None)
    check(0<accepted<checks)
    return checks,accepted


if __name__=='__main__':
    print(*run())
