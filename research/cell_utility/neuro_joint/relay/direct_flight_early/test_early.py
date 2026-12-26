from unittest import TestCase
from ..direct_flight_synergy.links import Request
from ..direct_flight_mesh.model import Work
from ..direct_flight_mesh.test_mesh import fixture
from ..direct_flight_mesh.audit import verify
from ..direct_flight_half.test_half import A,B,D
from .workers import launch
from .stream import Buyer


def mutual():
    edges = {0:(0,1),1:(2,4)}
    work = [Work(0,edges) for _ in range(8)]
    work[1].legs[0].update([A,B,D])
    work[2].legs[0].update([(2,5,*A[2:]),(5,4,*B[2:]),(2,4,*D[2:])])
    for i in (0,1,2):
        k = int(i==1)
        work[i].direct[4] = Request(32+i,3*k,*edges[k],120)
        work[i].outcomes[32+i] = True
    return work


class Protocol(TestCase):
    def test_mutual(self):
        baseline = None
        for early in (False,True):
            for reverse in (False,True):
                reports,_ = launch(mutual(),("gate",early),reverse)
                out = verify(reports)
                self.assertEqual(out["sales"],[[32,2],[33,4],[34,2]])
                for i in range(3):
                    self.assertEqual(reports[i]["waits"][0][:2],[32+i,0 if early else 4])
                if baseline:
                    self.assertEqual(out,baseline)
                baseline = out

    def test_joint(self):
        for early in (False,True):
            reports,_ = launch(fixture(),("learn2",early),False)
            self.assertEqual(verify(reports)["sales"],[[452,10]])
            self.assertEqual(reports[4]["waits"][0][:2],[452,0 if early else 4])

    def test_omission(self):
        tape = mutual()
        tape[1].omit_result = True
        with self.assertRaises((EOFError,OSError,ValueError)):
            launch(tape,("gate",True),False)

    def test_boundaries(self):
        for j in range(4):
            tape = fixture()[4]
            for early in (False,True):
                b = Buyer(4,tape,"gate",early)
                # Open a new day using a prior barrier, without reading the buyer batch.
                tape.direct = {4+j:Request(8*(4+j)+4,0,0,1,120)}
                e = 8*(4+j)+4
                tape.outcomes = {e:True}
                tape.legs[4+j] = {A,B,D}
                list(b.advance(1,0))
                b.public[0] = 95
                engine = b.advance(2,0)
                ask = next(engine)
                self.assertEqual(ask,(e,0,120))
                self.assertEqual(bool(b.local.legs),not early)
                b.result(ask,2)
                b.confirmed(e)
                next(engine)
                self.assertEqual(b.waits[0][1],0 if early else 4-j)
