from unittest import TestCase

from . import replay as r
from ..student_teacher_coldmeta.test_probe import blocks

w,p=r.w,r.p


class Receive(TestCase):
    def test_endpoints(self):
        fixture=blocks()
        workers={i:w.Owner(i,data) for i,data in fixture.items()}
        commands=[(w.CACHED,1,0,w.VOID,w.VOID,0,0)]
        batch=[]
        for i in (1,3,12,24):
            for donor in (w.VOID,1):
                cmd=(w.CACHED,len(commands)+1,0,i-1,donor,i,0)
                batch.append((i,r.t.live.fee(workers[i].evaluate(cmd,b"")[0])))
                commands.append(cmd)
        # Fill the remaining owner and teacher events to exercise complete price checks.
        for i in p.IDS:
            if i in (1,3,12,24):
                continue
            cmd=(w.CACHED,len(commands)+1,0,i-1,w.VOID,i,0)
            batch.append((i,r.t.live.fee(workers[i].evaluate(cmd,b"")[0])))
            commands.append(cmd)
        for j in (1,2):
            commands.append((w.CACHED,len(commands)+1,j,w.VOID,w.VOID,0,0))
        prices,fees=r.c.charges(workers,batch)
        order=[0,1,511,512,0]
        answers,events,times=r.host.transaction(order,fixture,commands)
        self.assertTrue(all(answer==answers[0] for answer in answers))
        stats=r.verify(events,order,commands,fees,batch,prices)
        self.assertEqual(stats[0]["bytes"]-stats[-1]["bytes"],768-360)
        events[0][1].pop()
        with self.assertRaises(ArithmeticError):
            r.verify(events,order,commands,fees,batch,prices)
