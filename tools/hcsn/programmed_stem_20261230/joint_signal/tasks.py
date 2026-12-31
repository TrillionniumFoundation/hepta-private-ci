"""New compositions in a disposable supply desk. Never pass a status enum into the producer."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_counter'))
from box import Counter,Note

# kind, first, rate, n, reference quantity. No reference enters a packet before calculation.
DEV=((1,6,3,2,9),(2,4,3,3,52))
HOLD=((1,5,3,2,8),(1,5,3,4,14),(0,6,3,3,27),(0,3,3,6,63),
      (2,8,3,3,104),(2,5,2,6,315),(3,3,3,6,729),(2,5,3,6,1820))
STATES=('wait','held','void','denied')
DIGITS='zero one two three four five six seven eight nine'.split()
EXTRA='available again ready stop over paid pending closed yes hold no deny'.split()


def tasks(held):
    from counter import Desk
    from cases import Task
    desk=Desk()
    app=Counter()
    for j,(kind,x,d,n,quantity) in enumerate(HOLD if held else DEV):
        expr=Task(kind,d,n,3999).text()
        state,p=desk.plan(x,expr,1000+j)
        if state!='request' or p.amount!=quantity:
            raise ValueError('quantity fixture')
        denied=Note(2000+j,0,0,kind,x,d,n,p.amount-1,p.amount)
        receipts=[app.receive(p.wire(i)) for i in (1,2,3)]
        receipts.append(app.receive(denied.wire(1)))
        for expected,wire in enumerate(receipts,1):
            action,note=Note.unpack(wire)
            if action!=expected or note.amount!=quantity:
                raise ValueError('receipt fixture')
            yield wire,(STATES[expected-1],quantity)


def phrase(target):
    state,n=target
    return ' '.join([state]+[DIGITS[int(c)] for c in str(n)])
