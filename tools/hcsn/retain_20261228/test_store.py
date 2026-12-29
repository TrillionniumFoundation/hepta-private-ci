from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import numpy as np
from .field import (Accumulator,COUNT,D,EMPTY,NUM,Table,key,merge,query,symbols)
from .store import Store,OVERHEAD
from .protocol import Dictionary,operations


class Retain(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.m = SimpleNamespace(parent='ab'*32,lexicon=np.zeros((733,4),'<f4'))
        self.cell = Store(self.dir/'db',Table(),self.m)
        self.cell.initialize()
        self.k = query(0,self.m.lexicon)

    def test_ownership(self):
        self.cell.apply(0,0,0,self.k,'put',1)
        with self.assertRaises(ValueError):
            self.cell.apply(1,0,1,self.k,'delete')
        with self.assertRaises(ValueError):
            self.cell.apply(True,1,0,self.k,'put',7)
        self.cell.apply(1,1,0,self.k,'put',12)
        self.assertEqual(self.cell.lookup(self.k,0),(2,1,1))
        self.assertEqual(self.cell.lookup(self.k,2),(2,0,EMPTY))
        self.assertEqual(self.cell.lookup(self.k),(2,('conflict',None)))
        self.cell.apply(0,0,1,self.k,'undo')
        self.assertEqual(self.cell.lookup(self.k),(3,('found',12)))
        with self.assertRaises(ValueError):
            self.cell.apply(0,0,2,self.k,'undo')

    def test_cas_and_deletion(self):
        self.cell.apply(2,2,0,self.k,'put',0)
        self.cell.apply(2,2,1,self.k,'delete')
        with self.assertRaises(ValueError):
            self.cell.apply(2,2,0,self.k,'put',7)
        self.assertEqual(self.cell.lookup(self.k),(2,('empty',None)))
        self.cell.apply(2,2,2,self.k,'undo')
        self.assertEqual(self.cell.lookup(self.k),(3,('found',0)))

    def test_bad_encoded_keys(self):
        for q in (self.k[:-1],self.k.astype('<i4'),self.k+1,self.k*0):
            with self.assertRaises(ValueError):
                key(q,self.m.lexicon)
        with self.assertRaises(ValueError):
            query(COUNT,self.m.lexicon)
        for i in range(COUNT):
            self.assertEqual(key(query(i,self.m.lexicon),self.m.lexicon),i)
        q = self.k.copy()
        q[0] += 1024
        with self.assertRaises(ValueError):
            key(q,self.m.lexicon)

    def test_snapshot_integrity(self):
        b = self.cell.current.read_bytes()
        self.assertEqual(len(b),OVERHEAD+NUM)
        for payload in [b[:-1],b+b'0',b[:5]+bytes([b[5]^1])+b[6:]]:
            self.cell.current.write_bytes(payload)
            with self.assertRaises(ValueError):
                self.cell.lookup(self.k)
        self.cell.current.write_bytes(b)
        self.cell.parent = '00'*32
        with self.assertRaises(ValueError):
            self.cell.apply(0,0,0,self.k,'put',4)

    def test_recover_staged(self):
        def interrupt(phase):
            if phase=='staged':
                raise RuntimeError('stop')
        with self.assertRaises(RuntimeError):
            self.cell.apply(0,0,0,self.k,'put',1,hook=interrupt)
        self.assertTrue(self.cell.stage.exists())
        self.assertEqual(self.cell.lookup(self.k,0),(0,0,EMPTY))
        self.assertFalse(self.cell.stage.exists())

    def test_oracle(self):
        expected = Dictionary()
        for gen,(phase,owner,k,op,value) in enumerate(operations(),1):
            self.assertEqual(expected.put(owner,k,op,value)[0],gen)
            if gen==NUM:
                full = expected.full()
            if gen==3*NUM:
                self.assertEqual(expected.full(),[EMPTY]*NUM)
            if gen==4*NUM:
                self.assertEqual(expected.full(),full)
        self.assertEqual(gen,968)
        self.assertEqual(expected.lookup(0),('conflict',None))

    def test_alphabet(self):
        bits = np.arange(16)[:,None]&(1<<np.arange(4))
        rows = np.vstack((np.where(bits,2,-6),np.zeros((1,4))))
        np.testing.assert_array_equal(symbols(rows),np.arange(17))
        for invalid in [np.array([[2,0,-6,2]]),np.array([[1,1,1,1]])]:
            with self.assertRaises(ValueError):
                symbols(invalid)
        self.assertEqual(merge([7,7,EMPTY]),('found',7))

    def test_native_add_subtract(self):
        try:
            import hepta.hia_agent_assembly
        except ImportError:
            self.skipTest('HIA compiler needed')
        core = Accumulator(self.dir)
        a = np.arange(-D//2,D//2,dtype='<i8')
        diff = np.array([-1,0,1,2],'<i8')
        f = np.zeros((4,D),'<i8')
        core(a,diff,f)
        np.testing.assert_array_equal(f,diff[:,None]*a)
        core(a,-diff,f)
        self.assertFalse(f.any())
        with self.assertRaises(ValueError):
            core(a,3*diff,f)

    def test_interleaved_undo_requires_exact_key(self):
        self.cell.apply(0,0,0,self.k,'put',10)
        q2 = query(1,self.m.lexicon)
        with self.assertRaises(ValueError):
            self.cell.apply(0,0,1,q2,'undo')
        self.cell.apply(0,0,1,self.k,'undo')
        self.assertEqual(self.cell.lookup(self.k,0),(2,2,EMPTY))

    def test_budget_and_lazy(self):
        from .storage import Padded,Reduced,Physical
        f = SimpleNamespace(origin=np.zeros((D,D),'<f4'))
        engine = Reduced(f,None)
        data = engine.initial()
        self.assertEqual(engine.expand(data),bytes(Physical.width))
        for width in (Physical.width,Reduced.width):
            table = Padded(width)
            before = table.initial()
            after = table.update(before,NUM-1,EMPTY,4)
            self.assertEqual(len(after),width)
            self.assertEqual(table.read(after,np.array([NUM-1])).item(),4)
            self.assertEqual(after[NUM:],bytes(width-NUM))
