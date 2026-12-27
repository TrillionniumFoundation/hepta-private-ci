import unittest
from itertools import product,combinations
from types import SimpleNamespace as NS
from .task import decide,truth,floor,order,METHODS,acquire,play,reason
from .replay import tags


def fact(base,values):
    known = ("available","cancelled","landed")
    ids = range(len(values))
    for n in range(len(values)+1):
        for subset in combinations(ids,n):
            missing = [i for i in ids if i not in subset]
            for rest in product(known,repeat=len(missing)):
                witness = list(values)
                for k,v in zip(missing,rest,strict=True):
                    witness[k] = v
                if truth(base,witness)!=truth(base,values):
                    break
            else:
                return n
    raise AssertionError("fully known")


def fixture(ts="2024-05-14T15:00:00",status="available"):
    info = NS(user_id="u",reservation_id="k",created_at=ts,cabin="economy",
              insurance="no",status=None,flights=[NS(flight_number="f",date="2024-05-15")]*2)
    return NS(get_reservation_details=lambda k:info,get_flight_status=lambda f,d:status)


class Test(unittest.TestCase):
    def test_minimum(self):
        for size in range(1,5):
            for values in product(("available","landed","cancelled"),repeat=size):
                for base in (False,True):
                    self.assertEqual(floor(values),fact(base,values))
                    legs = tuple((str(i),"2024-05-15") for i in range(size))
                    table = dict(zip(legs,values,strict=True))
                    for method in METHODS:
                        keys = order(legs,method,{})
                        a,events = decide(base,keys,table.__getitem__,method=="full")
                        self.assertEqual(a,truth(base,values))
                        self.assertGreaterEqual(len(events),floor(values))

    def test_boundaries(self):
        for ts,value in (("2024-05-14T15:00:00","confirm"),("2024-05-15T15:00:00","confirm"),
                         ("2024-05-14T14:59:59","decline"),("2024-05-15T15:00:01","abstain"),
                         ("2024-05-15T15:00:00-05:00","abstain")):
            answer,events = play(fixture(ts),"u","k",reason("k"),"original",{})
            self.assertEqual(answer,value)
            self.assertEqual(len(events),int(value!="abstain"))
        self.assertIsNone(acquire(fixture(),"other","k","weather")[0])
        self.assertEqual(play(fixture(status="missing"),"u","k","change","original",{})[0],"abstain")

    def test_coverage(self):
        legs = (("f","d"),("f","e"))
        self.assertEqual(tags(legs,{legs[0]},{"f"}),["all","pair/partial","number/all"])
        self.assertEqual(tags(legs,set(),set()),["all","pair/none","number/none"])
        self.assertEqual(tags({},set(),set()),["all","unavailable"])

    def test_order(self):
        legs = (("f","late"),("g","early"),("h","early"))
        self.assertEqual(order(legs,"fitted",{"early":[3,3]}),(legs[1],legs[2],legs[0]))
        self.assertEqual(order(legs,"fitted",{}),legs)
        seen = []
        def fetch(k):
            seen.append(k)
            return "flying"
        self.assertEqual(decide(True,legs,fetch)[0],"refer")
        self.assertEqual(seen,[legs[0]])
