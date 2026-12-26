from unittest import TestCase
import zlib

from ..student_teacher_sufficient.test_records import trial
from . import binary as b


class Archive(TestCase):
    def test_round_trip(self):
        rows = b.x.m.positions(4,trial((2,1,0,1)))
        for mode in b.MODES:
            items = rows if mode=="positions" else tuple(map(b.x.encode,rows))
            source = {k:[items,items] for k in ("gpt","claude")}
            for pool in (False,True):
                packed = b.serialize(source,mode,pool)
                blob = zlib.compress(packed,6)
                self.assertEqual(b.restore(blob,mode,pool),source)
                for broken in (blob+b"x",blob[:-1],zlib.compress(packed[:-1],6)):
                    with self.assertRaises(ValueError):
                        b.restore(broken,mode,pool)

    def test_max_lengths(self):
        stored = b.x.s.View(256,tuple(range(256)),tuple(range(256))*4,"known").observer()
        context = b.x.r.Context(stored,"tool","order",True)
        for target in (range(-16,0),range(240,256)):
            row = b.x.r.Turn(2,context,frozenset(target))
            for mode in b.MODES:
                value = row if mode=="positions" else b.x.encode(row)
                self.assertEqual(b.unpack(2,b.pack(value,mode),mode),value)
