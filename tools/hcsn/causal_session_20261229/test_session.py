import tempfile
from pathlib import Path
from unittest import TestCase
import json
from session import replay,fixture,split
from apply import score


class TestSession(TestCase):
    def test_holdout(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            for i,(x,y) in enumerate(fixture(),1):
                (root/f'support{i}.txt').write_bytes(x)
                (root/f'query{i}.txt').write_bytes(y)
            archive=root/'final.npz'
            a=replay('0.1B',root,export=archive)
            data=fixture()[-1][1]
            s=score(archive,a['export_sha256'],data)
            self.assertEqual(s['head'],a['episodes'][-1]['candidate'])
            self.assertEqual(s['scores']['candidate']['nll'],a['episodes'][-1]['metrics']['local'])
            self.assertRaises(ValueError,score,archive,'0'*64,data)
            (root/'query4.txt').write_bytes(b'Unrelated final observation.')
            b=replay('0.1B',root)
            self.assertEqual(a['episodes'][:-1],b['episodes'][:-1])
            self.assertNotEqual(a['episodes'][-1]['metrics'],b['episodes'][-1]['metrics'])
            for k in ('outer','candidate','reset'):
                self.assertEqual(a['episodes'][-1][k],b['episodes'][-1][k])

    def test_boundaries(self):
        for n in (2,64,65,66,65537):
            self.assertEqual(sum(len(x)-1 for x in split(bytes(n))),n-1)
        for n in (0,1,65538):
            self.assertRaises(ValueError,split,bytes(n))

    def test_archive(self):
        for p in sorted((Path(__file__).parent/'results').glob('*.json')):
            a=json.loads(p.read_bytes())
            self.assertEqual(len(a['episodes']),4)
            self.assertEqual(a['episodes'][0]['reset'],a['episodes'][0]['candidate'])
            for previous,later in zip(a['episodes'],a['episodes'][1:]):
                self.assertEqual(previous['update']['after'],later['outer'])
            self.assertFalse(a['automatic_adoption'])
