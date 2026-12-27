"""API durability and post hoc hard-gradient comparisons."""
import dataclasses
import unittest
from unittest.mock import patch
from ahead import compile_public,prepare
from task import (np,worlds,DEV,HERE,digest,MODEL,CTX,Counter,F,json,present,tag)
from test_schedule import stream
from native import CLEAN,encoded
from audit import source
import native


class Entry(unittest.TestCase):
    def test_identity_and_deterministic(self):
        p=worlds.sample(DEV,2,'development')[1]
        with patch.object(native,'minimize',None),patch.object(CTX,'Oracle',None):
            job,batch=prepare(p,'single')
            self.assertEqual(job.fallback,'deterministic')
            self.assertEqual(len(job.choices),1)
            self.assertEqual(present(p,job.activate(p,lambda:None)),batch[0][1])
            self.assertEqual(compile_public(p,'single'),job)
        with self.assertRaises(ValueError):
            job.activate(dict(p,prior_distance=.125 if p['prior_distance']!=.125 else .375))
        w,entry=job.choices[0]
        bad=dataclasses.replace(entry,archive='wrong')
        with self.assertRaises(ValueError):
            dataclasses.replace(job,choices=((w,bad),)).activate(p)
        self.assertEqual(CLEAN,encoded(MODEL))

    def test_randomized_frozen(self):
        p=worlds.sample(DEV,4,'development')[-1]
        with patch.object(native,'minimize',None),patch.object(CTX,'Oracle',None):
            job,batch=prepare(p)
        self.assertGreater(len(batch),1)
        q=F(0)
        for weight,t in batch:
            actor=job.activate(p,stream(q+weight/2))
            self.assertEqual(present(p,actor),t)
            q+=weight
        self.assertEqual(q,1)

    def test_tape(self):
        p=worlds.sample(DEV,2,'development')[1]
        job,batch=prepare(p,'tape')
        self.assertEqual(job.fallback,'tape')
        self.assertEqual(len(batch),1)
        self.assertEqual(present(p,job.activate(p)),batch[0][1])

    def test_supplement(self):
        first=source()
        for name in ('hard','direct_check'):
            document=json.loads((HERE/(name+'.json')).read_bytes())
            for k,h in document['source'].items():
                self.assertEqual(digest(HERE/k),h)
        strict=json.loads((HERE/'hard.json').read_bytes())
        for key,panel in strict['panels'].items():
            counts=panel['counts']
            self.assertEqual(counts['targets'],first['results'][key]['counts']['direct_all_attempts'])
            self.assertEqual(counts['targets'],counts['hard_pass'])
            self.assertLessEqual(panel['hard_calls']['max'],2048)
            self.assertEqual(document['results'][key]['plans'],first['plans'][key]['direct'])


if __name__=='__main__':
    unittest.main()
