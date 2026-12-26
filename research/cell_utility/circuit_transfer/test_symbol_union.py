import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import unittest
import zlib

import numpy as np

import symbol_cell as s
import symbol_cpu as cpu
import symbol_fit as fit
import symbol_relay as relay
import symbolic_tape as tape
import symbol_union as u


def test_block(name="p",slot=0,band=0,seq=0):
    episodes = [[[3,4,["observed_only",name],name],[6,0,[name],"reply"]]]*8
    return s.packet([0,slot,band,seq],episodes)[0]


def frame(*args,**kwargs):
    return zlib.compress(test_block(*args,**kwargs))


def json_file(name):
    return json.loads((fit.HERE/name).read_bytes())


class Symbolic(unittest.TestCase):
    def test_partition(self):
        for i in range(0,128,8):
            self.assertEqual(sorted((relay.slot(k),k%2) for k in range(i,i+8)),
                             [(s,j) for s in range(4) for j in range(2)])

    def test_bits(self):
        for n in [0,1,1<<63,(1<<64)-1,426841]:
            self.assertEqual(tape.bits(tape.values(n)),n)
        for n in [1<<64,True,-1]:
            self.assertRaises(ValueError,tape.values,n)
        self.assertRaises(ValueError,s.lifted,[[[0,0,[],"bad name"]]]*8)

    def test_missing_repeated_conflicting(self):
        l = u.Ledger(0)
        self.assertTrue(l.receive(frame()))
        self.assertFalse(l.receive(zlib.compress(test_block(),1)))
        self.assertRaises(ValueError,l.receive,frame("q"))
        self.assertRaises(ValueError,l.select,1,4)
        self.assertRaises(ValueError,l.select,3,1)
        self.assertRaises(ValueError,u.Ledger(1).receive,frame())
        for band in (2,3,1):
            self.assertTrue(l.receive(frame(band=band)))
        self.assertEqual(l.select(1,4)[0][64,64],64)
        self.assertEqual(l.select(1,1)[0][64,64],16)

    def test_withdraw_and_rejoin(self):
        l = u.Ledger(0)
        l.receive(frame())
        l.receive(frame("q",1))
        g,h,mapping,labels = l.select(3,1)
        self.assertEqual(set(mapping),{"p","q","observed_only"})
        self.assertNotIn("observed_only",labels)
        l.remove(0)
        self.assertFalse(any(k[0]==0 for k in l.rows))
        self.assertRaises(ValueError,l.select,3,1)
        self.assertRaises(ValueError,l.receive,frame(seq=1))
        self.assertNotIn("p",l.select(2,1)[2])
        self.assertNotIn("p",l.select(2,1)[3])
        self.assertEqual(l.enroll(0),1)
        self.assertRaises(ValueError,l.receive,frame())
        l.receive(frame(seq=1))
        g2,h2,m2,y2 = l.select(3,1)
        np.testing.assert_array_equal(g,g2)
        np.testing.assert_array_equal(h,h2)
        self.assertEqual((mapping,labels),(m2,y2))

    def test_bad_structure(self):
        wire = frame()
        for msg in (wire[:-1],wire+b"#",b"!",zlib.compress(bytes(140001))):
            self.assertRaises(ValueError,u.Ledger(0).receive,msg)
        raw = test_block()
        hdr,body = raw.split(b"\n")
        self.assertRaises(ValueError,u.decode,raw[:-1])
        self.assertRaises(ValueError,u.decode,hdr+b"\n"+bytes(len(body)))
        self.assertRaises(ValueError,u.decode,hdr+b"\n"+b"\xff"*len(body))
        for i,value in [(1,[0,0,True,0]),(2,True),(3,["q","q"]),(4,[0,64,64]),(5,[90])]:
            changed = json.loads(hdr)
            changed[i] = value
            self.assertRaises(ValueError,u.decode,s.seal(changed,body))

    def test_no_double_count(self):
        record = u.decode(test_block())
        self.assertRaises(ValueError,u.combine,[record,record])
        second = u.decode(test_block(band=1,seq=1))
        self.assertRaises(ValueError,u.combine,[record,second])

    def test_separate_solver(self):
        raw = [test_block("p"),test_block("q",1)]
        g,h,table,labels = u.combine([u.decode(r) for r in raw])
        q,_ = u.publish(g,h)
        self.assertEqual(cpu.seal(g,h,table,labels,q),cpu.independent([s.parse(r) for r in raw]))

    def test_saved(self):
        data = json_file("symbol_receipt.json")["records"]
        self.assertEqual(len(data),96)
        self.assertEqual(sum(r["n"] for r in data),11352)
        self.assertTrue(all(r["compressed"]>r["rows_z"] for r in data))
        lock = json_file("symbol_lock.json")
        self.assertEqual(len(lock),180)
        self.assertEqual(sum(r["parameters"] for r in lock.values()),1675383)
        self.assertEqual(sum(r.get("removed",0) for r in lock.values()),8)
        self.assertEqual(sum(r.get("moves",0) for r in lock.values()),15)
        self.assertEqual(sum(r.get("forgotten_blocks",0) for r in lock.values()),120)
        digest = sha256(s.compact({k:r["receipt"] for k,r in lock.items()})).hexdigest()
        self.assertEqual(json_file("symbol_cpu_checks.json")["aggregate"],digest)

    @unittest.skipUnless(os.getenv("SHOW80"),"requires temporary public projections")
    def test_rebuild(self):
        path = Path(os.environ["SHOW80"])/"pub80a"
        source,response = fit.load(path)
        for i,d in enumerate(response):
            rows = relay.verify(relay.batches(source,i),d)
            for r,old in zip(rows,json_file("symbol_receipt.json")["records"][i*24:i*24+24],strict=True):
                for key in ("n","sha","plain","rows","symbols","width","columns"):
                    self.assertEqual(r[key],old[key])
        expected = json_file("symbol_lock.json")
        by_cpu = cpu.repeat(response)
        self.assertEqual(by_cpu,{k:r["receipt"] for k,r in expected.items()})
        self.assertEqual(fit.bind(source,response)[0],expected)

    @unittest.skipUnless(os.getenv("TELE") and os.getenv("MODES72"),"requires public originals")
    def test_project(self):
        v = tape.export(Path(os.environ["TELE"]),Path(os.environ["MODES72"]),"ordinary","no-user")
        self.assertEqual(tape.identify(v),json_file("symbol_receipt.json")["public"])


if __name__=="__main__":
    unittest.main()
