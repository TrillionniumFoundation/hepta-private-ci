import asyncio
from io import BytesIO
import os
from tempfile import gettempdir
import unittest

from host.native_cell.exercise import offline
from prefix import encoded
from .protocol import HEADER, REF, OK, DENY
from .shortwire import number, take, request, restore, remember, shrink, expand, frame, receive, STYLES
from .short import paired


class Wire(unittest.TestCase):
    def test_varints_and_ack(self):
        for i in (0,1,127,128,129,2**16-1,2**63-1):
            self.assertEqual(take(BytesIO(number(i))),i)
        for bad in (b"",b"\x80",b"\x80\x00",b"\x80"*9):
            with self.assertRaises(ValueError):
                take(BytesIO(bad))
        for reply in (b"K",b"N",b"K\0",b"D\1",b"K\2",b"K\1\2"):
            self.assertEqual(expand(shrink(reply)),reply)

    def test_frames(self):
        for key in (1, 127, 128, 65535):
            for kind in range(5):
                for lane in range(2):
                    for n in (1,256):
                        data = HEADER.pack(key,kind,lane,n)+b"\x9a"
                        for raw in (b"P"+data,b"S"+data,b"V"+REF.pack(key,kind,lane)):
                            self.assertEqual(restore(request(raw,{}),{}),raw)
                            for style in STYLES:
                                self.assertEqual(receive(style,BytesIO(frame(style,raw))),raw)

    def test_table(self):
        v = ["0a"*32, "1f"*32, 55, "c9"*32, 27]
        scores = [1,2,3,4,2**24-1]
        packet = b"B"+encoded([1,"B",v,scores])
        table = {}
        remember(table,packet,DENY)
        self.assertFalse(table)
        first = request(packet,table)
        self.assertEqual(restore(first,table),packet)
        remember(table,packet,OK)
        short = request(packet,table)
        self.assertEqual(restore(short,table),packet)
        self.assertLess(len(short), len(first))
        with self.assertRaises(ValueError):
            restore(short,{})
        for i, value in enumerate([*v,scores]):
            fields = [*v,scores]
            fields[i] = ("ff"*32 if isinstance(value,str) else
                         list(reversed(scores)) if i == 5 else value+1)
            changed = b"B"+encoded([2,"B",fields[:5],fields[5]])
            self.assertEqual(restore(request(changed,table),table),changed)


@unittest.skipUnless(os.environ.get("SWITCH_SYNTHETIC_TEST") == "1", "explicit SDK opt-in")
class Synthetic(unittest.TestCase):
    def test_crossed(self):
        worker = os.environ["HEPTA_CELL_BIN"]
        teacher = dict(gpt=((), (1,))*8, claude=((1, 2, 1),)*8)
        groups = [[[(2,),(),(1,), (2,1)]],[[(2,), (1,)]], [[(), (2,1)]]]
        gettempdir()
        with offline():
            data = asyncio.run(paired("airline",worker,teacher,groups))
        for name, count, q in (("prior",15,6),("full",18,4)):
            summary = data[name]["costs"]
            self.assertEqual(summary["cached"]["reuse"]["reuse_q"],q)
            for style in STYLES:
                self.assertEqual(summary[style]["receiver"]["stats"]["deliveries"],count)
                self.assertEqual(summary[style]["costs"]["repeat"]["n"],count)
                self.assertEqual(summary[style]["receiver"]["work"]["Score_processes"],9 if name=="prior" else 12)
        self.assertTrue(data["check"]["controls"]["same_values_old_epoch_refused"])
