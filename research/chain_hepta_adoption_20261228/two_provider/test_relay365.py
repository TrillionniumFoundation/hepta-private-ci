"""Local synthetic binary fixtures. No real model, training, scores or transport."""
from pathlib import Path
import hashlib
import json
import runpy
import struct
import tempfile
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
R=runpy.run_path(str(HERE/'relay365.py'))
sha=lambda raw:hashlib.sha256(raw).hexdigest()


def fake(j,changed):
    header=struct.pack('<18d',*[1+j*changed]*18)
    payload=struct.pack('<2755f',*range(j*3000,j*3000+2755))
    return header+payload


class TestProtocol(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)

    def setup_pair(self,changed=False):
        self.inputs={'F':fake(0,changed),'M':fake(1,changed)}
        refs={}
        for name,data in self.inputs.items():
            (self.root/name).write_bytes(data)
            refs[name]=(sha(data),sha(struct.pack('<2773d',*struct.unpack('<18d2755f',data))))
        local=patch.dict(R['KNOWN'],refs)
        local.start()
        self.addCleanup(local.stop)
        self.set=self.root/'set'
        self.pack=R['main'](['pack',self.root/'F',self.root/'M',self.set]+(['--separate-header'] if changed else []))
        self.pin=self.pack['pin']
        self.store=self.root/'dest'
        self.paths={}
        self.serves=[]
        for h in 'AB':
            args=['serve',self.set/(h+'.pkg')]
            tasks=[]
            for seq in ('cold','switch','onlyA','onlyB','afterA','afterB'):
                if h not in self.pack['stages'][seq]['requests']:continue
                request=self.pack['stages'][seq]['requests'][h]
                path=self.root/(seq+h)
                self.paths[seq+h]=path
                tasks.append(path)
                args+=[request['request_hex'],path]
            served=R['main'](args)
            self.serves.append(served)
            self.assertLess(served['package_B'],55*1024)
            for receipt,body in zip(served['replies'],tasks,strict=True):
                self.assertEqual([receipt['response_B'],receipt['sha']],[body.stat().st_size,sha(body.read_bytes())])

    def get(self,v,online,*args):
        return R['main'](['get',self.set/'index.bin',self.pin,self.store,v,online,*[self.paths[x]for x in args]])

    def test_switch(self):
        self.setup_pair()
        p=self.pack
        self.assertEqual((p['index_B'],p['unique_B']),(421,22184))
        self.assertEqual([p['packages'][s][0] for s in 'AB'],[13796]*2)
        self.assertEqual(R['main'](['plan',self.set/'index.bin',self.pin,self.store,'F','AB'])['plan'],p['stages']['cold'])
        self.assertFalse(self.store.exists())
        a=self.get('F','AB','coldA')
        self.assertFalse(a['ready'])
        self.assertIsNone(a['active'])
        self.assertEqual(a['body_B'],6612)
        b=self.get('F','AB','coldB')
        self.assertEqual(b['active']['generation'],1)
        self.assertEqual(a['wire_B']+b['wire_B'],11320)
        self.assertEqual((self.store/'F.bin').read_bytes(),self.inputs['F'])
        a=self.get('M','AB','switchB')
        self.assertEqual(a['active'],b['active'])
        self.assertEqual(a['cached_B'],144)
        b=self.get('M','AB','switchA')
        self.assertEqual(b['active']['generation'],2)
        self.assertEqual(a['wire_B']+b['wire_B'],11176)
        self.assertEqual((self.store/'M.bin').read_bytes(),self.inputs['M'])
        r=self.get('F','AB')
        self.assertEqual((r['cached_B'],r['wire_B'],r['created'],r['active']['generation']),(11164,0,False,3))
        self.assertEqual(self.get('F','AB')['active'],r['active'])

    def test_independent_outages(self):
        self.setup_pair()
        for h,other in [('A','B'),('B','A')]:
            self.store=self.root/('first'+h)
            p=self.get('F',h,'only'+h+h)
            self.assertFalse(p['ready'])
            self.assertEqual(p['body_B'],6756)
            self.assertEqual(p['resume_AB']['body_B'],4408)
            self.assertEqual(p['resume_AB'],self.pack['stages']['after'+h])
            b=self.get('F','AB','after'+h+other)
            self.assertTrue(b['ready'])
            self.assertEqual(b['body_B'],4408)
            self.assertEqual((self.store/'F.bin').read_bytes(),self.inputs['F'])

    def test_distinct_headers(self):
        self.setup_pair(changed=True)
        self.assertFalse(self.pack['shared_header'])
        self.assertEqual((self.pack['index_B'],self.pack['unique_B']),(453,22328))
        self.assertEqual([self.pack['packages'][s][0] for s in 'AB'],[13972]*2)
        self.get('F','AB','coldA','coldB')
        p=self.get('M','AB','switchB','switchA')
        self.assertEqual((p['cached_B'],p['body_B']),(0,11164))
        self.assertTrue(p['ready'])

    def test_offline_replay(self):
        self.setup_pair()
        audit=runpy.run_path(str(HERE/'audit365.py'))
        r1=[self.get('F','AB','coldA'),self.get('F','AB','coldB'),self.get('M','AB','switchA','switchB'),self.get('F','AB')]
        self.store=self.root/'other'
        r2=[self.get('F','A','onlyAA'),self.get('F','AB','afterAB')]
        with patch.dict(audit['KNOWN'],json.loads(json.dumps(R['KNOWN']))):
            out=audit['review'](*json.loads(json.dumps([self.pack,self.serves,[r1,r2]])))
        self.assertEqual([s['wire_B']for s in out['stores']],[22496,11320])
        self.assertEqual([row[5]for row in out['stores'][0]['steps']],[0,1,2,3])

    def test_evidence_bindings(self):
        rows=json.loads((HERE/'evidence.json').read_text())['expected']
        for k in 'FM':
            self.assertEqual((rows[k]['packed'],rows[k]['expanded']),R['KNOWN'][k])


if __name__=='__main__':
    unittest.main()
