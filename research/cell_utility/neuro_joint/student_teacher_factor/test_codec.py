from random import Random
from unittest import TestCase

from ..student_teacher_equivalence import classes
from . import codec as k,witness

x = k.x


def check_case(obs,target):
    row = x.r.Turn(8,x.r.Context(obs,"tool","order",False),frozenset(target))
    fact = x.encode(row)
    raw = k.pack(fact)
    k.require(len(raw)==9 and k.unpack(8,raw)==witness.decode(8,raw)==fact,"independent decoders")


class Roundtrip(TestCase):
    def test_short(self):
        count = 0
        for n in range(5):
            for obs in classes.witnesses(n):
                for visible in classes.subset(n):
                    for outside in ((),(-1,),(-1,-2)):
                        check_case(obs,visible+outside)
                        count += 1
        self.assertEqual(count,3*(1+4*2+20*4+104*8+528*16))

    def test_long(self):
        rng = Random(625)
        for n in range(5,257):
            for _ in range(3):
                roster = tuple(range(n))
                obs = x.r.batch.Observation(roster,frozenset(rng.sample(roster,rng.randrange(0,n+1))),
                                            tuple(rng.choices(roster,k=rng.randrange(0,4*n+1))),"known")
                target = rng.sample(range(-1,n),rng.randrange(0,min(n+2,17)))
                check_case(obs,target)
        large = tuple(range(256))
        for read in ((),large):
            for refs in ((),large*4):
                v = x.s.View(256,read,refs,scope="known").observer()
                for target in ((),(-1,),tuple(range(16)),tuple(range(-16,0))):
                    check_case(v,target)

    def test_bad_length_and_range(self):
        for raw in (b"",bytes(8),bytes(10),k.LIMIT.to_bytes(9,"big")):
            for decoder in (k.unpack,witness.decode):
                with self.assertRaises(ValueError):
                    decoder(0,raw)
