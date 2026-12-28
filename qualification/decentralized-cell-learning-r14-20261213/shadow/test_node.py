from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import sqlite3
import zlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from node import Source,Replica,current,PACK,parse


class Test(unittest.TestCase):
    def setUp(self):
        self.folder=TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path=Path(self.folder.name)
        self.s=Source(self.path/'src',0,True)
        self.r=Replica(self.path/'rep',1,True)
        self.addCleanup(self.s.close)
        self.addCleanup(self.r.close)
        self.s.decide(1,0,'user',True)
        self.row=(1,0,2,3,4,7)

    def allow(self):
        self.s.decide(1,0,'provider',True)

    def push(self):
        msg=self.s.packet()
        h=sha256(msg).digest()
        status=self.r.deliver(msg,h)
        return [h],status

    def test_explicit(self):
        self.assertRaises(PermissionError,self.s.observe,[self.row])
        self.assertRaises(ValueError,self.s.decide,1,0,'provider',1)
        self.assertRaises(PermissionError,self.s.decide,1,1,'provider',True)
        self.allow()
        self.assertEqual(self.s.observe([self.row]),1)

    def test_rollback(self):
        self.allow()
        saved=self.s.packet()
        for bad in [(1,0,2,3,5,7),(1,0,8,True,0,7),(1,0,3,0,27,7),(1,0,3,2**61,0,7)]:
            self.assertRaises(ValueError,self.s.observe,[self.row,bad])
            self.assertEqual(self.s.packet(),saved)

    def test_terminal(self):
        self.allow()
        x=(1,0,2,1,9)
        self.assertRaises(ValueError,self.s.feedback,[x])
        self.s.observe([self.row])
        self.assertEqual(self.s.feedback([x,x]),1)
        self.assertRaises(ValueError,self.s.feedback,[(1,0,2,0,9)])
        self.assertEqual(parse(self.s.packet())[-3:],(1,1,9))
        self.s.decide(1,0,'provider',False)
        self.assertRaises(PermissionError,self.s.feedback,[x])
        self.assertEqual(parse(self.s.packet())[-3:],(0,0,0))

    def test_episode_anchor(self):
        self.allow()
        self.s.observe([self.row,(1,0,3,2,6,None)])
        self.assertRaises(sqlite3.IntegrityError,self.s.observe,[(1,0,9,1,3,7)])
        self.assertRaises(ValueError,self.s.feedback,[(1,0,3,1,10)])
        self.assertEqual(self.s.feedback([(1,0,2,1,10)]),1)

    def test_stale_counterexample(self):
        self.allow()
        self.s.observe([self.row])
        a,_=self.push()
        self.s.decide(1,0,'provider',False)
        # An old replica with a stale caller-supplied hash still gives the old prediction.
        self.assertEqual(self.r.predict(a,[3])[2],[4])
        with current([self.path/'src']) as locked:
            self.assertRaises(ValueError,self.r.predict,locked,[3])
        self.push()
        with current([self.path/'src']) as locked:
            self.assertEqual(self.r.predict(locked,[3])[2],[None])

    def test_empty_and_old(self):
        self.allow()
        self.s.observe([self.row])
        first=self.s.packet()
        a,_=self.push()
        self.assertEqual(self.r.predict(a,[3])[2],[4])
        self.s.decide(1,0,'user',False)
        b,_=self.push()
        self.assertRaises(ValueError,self.r.predict,a,[3])
        self.assertEqual(self.r.predict(b,[3])[2],[None])
        self.assertEqual(self.r.deliver(first,a[0]),'older')
        self.assertRaises(PermissionError,self.s.decide,1,0,'user',True)
        self.s.decide(1,1,'provider',True)
        self.assertRaises(PermissionError,self.s.observe,[(1,1,9,0,3,7)])

    def test_fork_and_bytes(self):
        self.allow()
        self.s.observe([self.row])
        msg=self.s.packet()
        self.push()
        self.assertEqual(self.push()[1],'duplicate')
        self.assertRaises(ValueError,self.r.deliver,msg,bytes(32))
        for m in [msg[:-2],msg+b'x',msg[:PACK.size],bytes(32)+msg[32:]]:
            self.assertRaises((ValueError,zlib.error),parse,m)
        with closing(Source(self.path/'fork',0,True)) as s:
            for role in ['user','provider']:
                s.decide(1,0,role,True)
            s.observe([(1,0,2,3,5,7)])
            alt=s.packet()
            self.assertRaises(ValueError,self.r.deliver,alt,sha256(alt).digest())

    def test_exclusive_identity(self):
        self.assertRaises(FileExistsError,Source,self.path/'src',0,True)
        self.assertRaises(ValueError,Source,self.path/'src',1)
        self.assertRaises(ValueError,Replica,self.path/'rep',2)
        self.assertRaises(ValueError,self.r.predict,[],[1])
        self.assertRaises(sqlite3.OperationalError,Source,self.path/'missing',0)
        self.assertFalse((self.path/'missing').exists())

    def test_concurrent_delivery(self):
        self.allow()
        def post(_):
            with closing(Source(self.path/'src',0)) as s:
                return s.observe([self.row])
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sum(pool.map(post,range(24))),1)
        self.assertEqual(parse(self.s.packet())[2][61,61],1)

    def test_interruption(self):
        self.allow()
        self.s.observe([self.row])
        h,_=self.push()
        # Kill an in-flight writer after deletion but before committing the withdrawal.
        program=("import os,sqlite3,sys; db=sqlite3.connect(sys.argv[1]); "
                 "db.execute('BEGIN IMMEDIATE'); db.execute('DELETE FROM events'); os._exit(29)")
        p=subprocess.run([sys.executable,'-B','-c',program,str(self.path/'src')])
        self.assertEqual(p.returncode,29)
        self.assertEqual(self.s.observe([self.row]),0)
        self.assertEqual(self.push(),(h,'duplicate'))
        self.s.decide(1,0,'user',False)
        with closing(Source(self.path/'src',0)) as s:
            self.assertRaises(PermissionError,s.observe,[self.row])


if __name__=='__main__':
    unittest.main()
