from unittest import TestCase
from .links import Request,front,send,cheapest,receive,HEAD,PIECE,INF
from .solicit import Service,provision
from .experiment import observe,solve

Q = Request(16,0,0,1,120)
LEFT = (0,3,60,300,1,35,50)
RIGHT = (3,1,3000,6000,1,60,80)


def instance(i,j):
    own,past = set(),[set() for _ in range(8)]
    for k,row in ((i,LEFT),(j,RIGHT)):
        (past[k] if k else own).add(row)
    local,answers,projected = observe(Q,own,past)
    return solve(Q,own,past,local,answers),local,answers,projected


class Witness(TestCase):
    def test_minimal(self):
        for a,b,kind in ((0,0,"local"),(1,1,"peer_complete"),(0,2,"buyer_plus_peer"),(1,2,"two_external")):
            solution,_,_,price = instance(a,b)
            self.assertEqual((solution["kind"],price),(kind,95))
            expected = sum(1<<i for i in {a,b} if i)
            self.assertEqual(solution["supports"],[expected])
            self.assertEqual(sum(solution["shares"]),5040 if expected else 0)
        self.assertEqual(instance(1,2)[0]["shares"],[0,2520,2520,0,0,0,0,0])

    def test_dominance(self):
        pieces = ((0,3,100,50),(0,3,180,60),(0,3,180,30),(1,3,2880,60),(1,3,2879,61))
        self.assertEqual(cheapest(front(pieces),120),90)
        self.assertEqual(len(front(pieces)),3)
        self.assertEqual(cheapest(front(pieces),90),INF)
        late = list(RIGHT)
        late[2] -= 1
        self.assertEqual(cheapest(send(Q,[LEFT,tuple(late)]).sent,120),INF)
        row = PIECE.pack(*pieces[0])
        with self.assertRaises(ValueError):
            receive(Q,HEAD.pack(Q.event,2)+row+row)
        with self.assertRaises(ValueError):
            receive(Q,HEAD.pack(Q.event,1)+row[:-1])

    def test_double(self):
        _,own,answers,_ = instance(1,2)
        p = Service((1,7,False,True))
        self.assertEqual(p.order(Q,own,answers.__getitem__),6)
        self.assertEqual(p.counts["queries"],2)
        self.assertEqual(p.counts["requests_wire"],48)
        self.assertEqual(p.counts["authorization_wire"],36)
        self.assertEqual(p.finish()["rewards"],[0,4000,4000,0,0,0,0,0])
        q = Service((1,7,True,False))
        self.assertEqual(q.order(Q,own,lambda _:self.fail("hidden remote")),0)
        self.assertEqual(len(provision((1,7,False,True))),21)
        answers[3] = answers[2]
        r = Service((1,7,False,False))
        self.assertEqual(r.order(Q,own,answers.__getitem__),6)
        self.assertEqual(r.counts["queries"],7)
        self.assertEqual(r.counts["repeated"],1)
        self.assertEqual(r.counts["empty"],4)
