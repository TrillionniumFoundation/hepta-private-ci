"""Synthetic histories only. Never retains a private support, head or token."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from unittest import TestCase,main
import json
import os
import subprocess
import sys
import session as api
from session import Store,Head,exact,model,HERE,load_table,LIMIT

TABLES=Path(os.environ.get('TABLES','tables')).resolve()
SIZE='0.1B'
A=(1,b'zero one zero\n')
B=(2,b'one one two\n')
C=(3,b'zero one three\n')


class Cases(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.op=exact.Kernel()
        cls.encoder,cls.table=load_table(TABLES,SIZE)

    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        self.store=Store(root/'edits',root/'receipt',TABLES,SIZE)
        self.root=root

    def baseline(self,supports,text):
        h=Head()
        for _,raw in supports:
            h.support(raw)
        i=int(self.encoder.encode(text)[-1])
        snap=exact.forecast(h,self.table[i],text)
        levels=tuple(level for level in snap.levels if level[2])
        return exact.Forecast(snap.masses,levels).all(exact.reference)

    def test_withdrawal_no_old_payload(self):
        paths=[]
        for i,b in (A,B,C):
            p=self.root/f'fiction-{i}'
            p.write_bytes(b)
            paths.append((i,p))
        s=self.store
        first=s.create(paths[:2])
        old=s._path(1,first)
        with patch.object(api,'read_weight',side_effect=AssertionError('no old load')):
            second=s.append(first,paths[:2],paths[2:])
        self.assertFalse(old.exists())
        after=s.distribution(second,b'one ',self.op)
        self.assertEqual(after,self.baseline([A,B,C],b'one '))
        paths[1][1].unlink()
        prior=s._path(2,second)
        # The old payload is unavailable. Rebuild only from the two remaining supports.
        prior.unlink()
        with patch.object(api,'read_weight',side_effect=AssertionError('payload should not be opened')):
            third=s.withdraw(second,[B[0]],[paths[0],paths[2]])
            self.assertRaises(ValueError,s.restore,second)
            self.assertRaises(ValueError,s.distribution,first,b'x',self.op)
            self.assertRaises(ValueError,s.withdraw,second,[1],[C])
            self.assertRaises(ValueError,s.append,second,[A,B,C],[(4,b'new')])
        actual=s.distribution(third,b'one ',self.op)
        self.assertTrue(any(x*actual[1]!=y*after[1] for x,y in zip(after[0],actual[0],strict=True)))
        self.assertEqual(self.baseline([A,C],b'one '),s.distribution(third,b'one ',self.op))
        # Old file names left by interrupted cleanup must not be opened.
        old.touch()
        prior.touch()
        original=api.read_weight
        called=[]
        def monitored(path):
            called.append(path)
            return original(path)
        with patch.object(api,'read_weight',monitored):
            self.assertEqual(s.restore(third)['support_ids'],[1,3])
            self.assertRaises(ValueError,s.restore,first)
            self.assertRaises(ValueError,s.restore,second)
            self.assertRaises(ValueError,s.evaluate,first,b'ab')
        self.assertEqual(called,[s._path(3,third)])
        blank=s.withdraw(third,[1,3],[])
        self.assertEqual(self.baseline([],b'one '),s.distribution(blank,b'one ',self.op))
        self.assertEqual(s.restore(blank)['steps'],0)
        self.assertFalse(s._path(3,third).exists())

    def test_support_and_profile_integrity(self):
        s=self.store
        p=s.create([A,B])
        with patch.object(api,'read_weight',side_effect=AssertionError('metadata must come first')):
            wrong=Store(s.storage,s.control,TABLES,'0.5B')
            self.assertRaises(ValueError,wrong.restore,p)
            self.assertRaises(ValueError,s.restore,'0'*64)
            self.assertRaises(ValueError,s.append,p,[B,A],[C])
            self.assertRaises(ValueError,s.append,p,[A,B],[B])
            self.assertRaises(ValueError,s.append,p,[A,B],[(4,b'a'*(LIMIT+1))])
            self.assertRaises(ValueError,s.withdraw,p,[2],[(1,b'fictional revision')])
            self.assertRaises(ValueError,s.withdraw,p,[7],[A,B])
            self.assertRaises(ValueError,s.withdraw,p,[2],[A,(2,self.root/'missing')])
            altered=api.profile(SIZE)
            altered['table']='b'*64
            with patch.object(api,'profile',return_value=altered):
                self.assertRaises(ValueError,s.restore,p)
        self.assertEqual(s.restore(p)['revision'],1)
        with patch.object(api,'read_weight',return_value=bytes(16)):
            self.assertRaises(ValueError,s.restore,p)
        # Same payload, different support binding.
        fresh=Store(self.root/'other-edits',self.root/'other-control',TABLES,SIZE)
        q=fresh.create([(5,A[1]),(6,B[1])])
        self.assertNotEqual(q,p)
        a=json.loads(s.current.read_bytes())
        b=json.loads(fresh.current.read_bytes())
        self.assertEqual(a['head'],b['head'])
        self.assertRaises(ValueError,fresh.restore,p)

    def test_disconnected_restore(self):
        s=self.store
        f=self.root/'invented'
        f.write_bytes(A[1])
        pin=s.create([(1,f)])
        f.unlink()
        cmd=[sys.executable,'-B',str(HERE/'session.py'),str(TABLES),SIZE,
             str(s.storage),str(s.control),'restore',pin]
        result=subprocess.run(cmd,capture_output=True,check=True)
        self.assertEqual(json.loads(result.stdout),s.restore(pin))
        self.assertEqual(s.restore(pin)['steps'],len(A[1])-1)
        self.assertRaises(ValueError,s.create,[])

    def test_repeated_queries_are_ephemeral(self):
        s=self.store
        pin=s.create([A])
        prompt=b'zero one '
        original=s.distribution(pin,prompt)
        query=prompt*8
        self.assertEqual(s.evaluate(pin,query,self.op),s.evaluate(pin,query))
        self.assertEqual(s.distribution(pin,prompt,self.op),original)
        self.assertRaises(ValueError,s.evaluate,pin,b'X')
        self.assertRaises(ValueError,s.evaluate,pin,b'Y'*(LIMIT+1))
        self.assertEqual(s.distribution(pin,prompt,self.op),original)

    def test_interrupted_publication_never_selects_pending(self):
        s=self.store
        p=s.create([A])
        prior=api.publish
        def interrupt(path,data):
            if path==s.current:
                raise OSError('simulated interruption before commit')
            prior(path,data)
        with patch.object(api,'publish',side_effect=interrupt):
            self.assertRaises(OSError,s.append,p,[A],[B])
        self.assertEqual(s.restore(p)['support_ids'],[1])
        self.assertEqual(list(s.storage.glob('e*-*.head')),[s._path(1,p)])
        second=s.append(p,[A],[B])
        self.assertEqual(s.restore(second)['support_ids'],[1,2])
        self.assertRaises(ValueError,s.restore,p)


if __name__=='__main__':
    main()
