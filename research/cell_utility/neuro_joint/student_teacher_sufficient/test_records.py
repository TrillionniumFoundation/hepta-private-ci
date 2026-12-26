from random import Random
from unittest import TestCase
import zlib

from . import records as x,storage as store

s = x.s
READ = s.ACTIONS_R.index("get_order_details")
GRANTS = dict(statistics=True,positions=True,aggregate=True,calibrate=True)


def trial(items):
    view = s.View(3,scope="known")
    yield s.Frame(0,"user",view)
    for j,item in enumerate(items):
        yield s.Frame(2*j+1,"assistant",calls=(READ,),observed=s.Outcome((item,)))
        # Uninformative result leaves the visible position view unchanged.
        yield s.Frame(2*j+2,"tool",view,slot=0)


def build(items):
    dev = x.Device(0)
    ticket = dev.grant(**GRANTS)
    dev.record(ticket,"gpt",0,0,lambda:trial(items),lambda:True,approved=True)
    packet, = dev.seal(ticket)
    return dev,ticket,packet


class Information(TestCase):
    def test_same_packet_different_calibration(self):
        a,grant,left = build((2,0,1))
        b,other,right = build((2,1,0))
        self.assertEqual(left.wire(),right.wire())
        programs = {k:{} for k in x.m.MASKS}
        programs[1]["1001.tool.order.0"] = "first"
        query = x.m.projection((left,),programs)
        self.assertNotEqual(a.answer(grant,query),b.answer(other,query))
        for d,ticket,items in ((a,grant,(2,0,1)),(b,other,(2,1,0))):
            full = x.m.positions(0,trial(items))
            self.assertEqual(d.answer(ticket,query),x.m.summarize({"gpt":[full]},query))
            self.assertTrue(all(type(row) is x.Fact for row in d.local["gpt"][0]))
            d.revoke(ticket)
            self.assertFalse(d.local)
            with self.assertRaises(PermissionError):
                d.answer(ticket,query)

    def test_inference_and_ambiguity(self):
        def fact(i):
            obs = s.View(3,references=(i,),scope="known").observer()
            ctx = x.r.Context(obs,"user","speech",True)
            return x.encode(x.r.Turn(0,ctx,frozenset([i])))
        self.assertEqual(fact(1),fact(2))
        self.assertNotEqual(fact(0),fact(1))
        self.assertEqual(fact(0).hit(x.m.RULES.index("first")),1)
        self.assertEqual(fact(0).size[x.m.RULES.index("roster")],3)

    def test_membership_and_full_storage(self):
        rng = Random(774)
        rows = []
        for j in range(60):
            n = 256 if j==0 else rng.randrange(18)
            past = tuple(sorted(rng.sample(range(n),rng.randrange(n+1))))
            refs = tuple(rng.choices(range(n),k=rng.randrange(4*n+1))) if n else ()
            obs = s.View(n,past,refs,"known").observer()
            ctx = x.r.Context(obs,"tool","mixed",bool(j%2))
            target = frozenset(rng.sample(range(-1,n),rng.randrange(min(n+2,16))))
            row = x.r.Turn(0,ctx,target)
            rows.append(row)
            fact = x.encode(row)
            sets = list(x.r.batch.options(obs)[1].values())
            for a in range(10):
                self.assertEqual(fact.hit(a),int(bool(target) and sets[a]==target))
                self.assertEqual(fact.size[a],len(sets[a]))
                for b in range(10):
                    self.assertEqual(fact.contains(a,b),sets[a]>=sets[b])
        summary = {"claude":[tuple(map(x.encode,rows))]*2}
        original = {"claude":[tuple(rows)]*2}
        p = x.packet(0,"claude",summary["claude"])
        self.assertEqual(p,x.l.local(0,"claude",rows*2))
        for compact,local in ((True,summary),(False,original)):
            for pooled in (False,True):
                body = zlib.compress(store.serialize(local,compact,pooled),6)
                self.assertEqual(store.restore_local(body,compact,pooled),local)
        for _ in range(20):
            req = tuple((k,tuple(rng.randrange(10) for _ in range(4))) for k,_ in p.states if "." in k)
            self.assertEqual(x.summarize(summary,req),x.m.summarize(original,req))

    def test_distinct_grant(self):
        dev = x.Device(0)
        with self.assertRaises(ValueError):
            dev.grant(**dict(GRANTS,statistics=False))
        ticket = dev.grant(**GRANTS)
        with self.assertRaises(ValueError):
            dev.record(ticket,"gpt",0,0,lambda:self.fail("unapproved"),lambda:True)
        self.assertEqual(dev.record(ticket,"gpt",0,0,lambda:trial((2,0,1)),
                                    lambda:False,approved=True),0)
        self.assertFalse(dev.local)
