"""Independent unseen value/state pairing contract."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_signal'))
import organ
from tasks import STATES,DIGITS,phrase
from box import Counter,Note

PRACTICE=(9,14,27,63)
NEW=(1,2,16,28,45,69,112,200,378,968,1701,2187)


def receipt(n,k):
    from box import iterative
    choices=(Note(7000+n,0,0,kind,x,d,p,3999,n) for kind in range(4)
             for x in range(10) for d in range(1+int(kind>=2),4) for p in range(2,7))
    note=next(m for m in choices if iterative(m)==n)
    app=Counter()
    wire=app.receive(note.wire(1))
    if k>0:
        wire=app.receive(note.wire(2))
    if k>1:
        wire=app.receive(note.wire(3))
    if k==3:
        # An already withdrawn item must not be reserved again under the same reference.
        wire=app.receive(note.wire(1))
    if Note.unpack(wire)!=(k+1,note):
        raise ValueError('bad reservation source')
    return wire,(STATES[k],n)


def deck(held):
    return [receipt(n,k) for n in (NEW if held else PRACTICE) for k in range(4)]
