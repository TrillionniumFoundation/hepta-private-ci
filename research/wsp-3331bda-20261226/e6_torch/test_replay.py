"""Stored device export and frozen scoring integrity."""
from pathlib import Path
import unittest,json,hashlib
import run as runner
from verify import np,e,ALL,train,HERE,sha,pack
import behavior,tables

class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seal,cls.r,cls.raw=runner.load(HERE)
        cls.data=json.loads((HERE/'results.json').read_bytes())
    def test_integrity(self):
        self.assertEqual(self.r['upload']['embedded_sha'],
                         '369b627539feb1ae98c77de34b80769033d6473ed047dc20a58f7d4390dd990e')
        self.assertEqual(sha(self.raw),'f0ac45496e20ac5e6c03cff005dd5cc69e7236578745c7dd6ebda5ee7adc789f')
        self.assertEqual(self.r['torch']['device'],'cuda')
        self.assertEqual(self.r['torch']['dtype'],'float64')
        self.assertEqual(self.r['torch']['steps'],[4096,4096,1024])
        self.assertEqual(self.data['seal'],sha(self.seal))
        self.assertEqual(self.data['seed'],runner.serve.TEST)
        self.assertEqual(self.data['blocks'],16)
        self.assertEqual(self.data['n'],512)
        self.assertLess(self.r['max_gradient_or_loss_error'],1.e-9)
    def test_runtime_receipt(self):
        gpu=json.loads((HERE/'gpu.json').read_bytes())
        self.assertEqual(gpu['output'],self.r['output'])
        self.assertEqual(gpu['weights'],self.r['torch']['weight_sha'])
        self.assertEqual(gpu['bytes'],len(self.raw))
        for k in ['input','seconds','torch','device','gpu']:
            self.assertEqual(gpu[k],self.r['torch'][k])
        for tag in self.r['host'].values():
            for method,cap in [('solve',1.17e-27),('nag4096',6.03e-29),('adam4096',6.08e-17)]:
                self.assertLess(tag['notes'][method]['certificate'][1],cap)

    def test_slice_reread(self):
        actors,stats=runner.verify.verify(self.raw)
        self.assertEqual(pack(stats),pack({k:self.r[k] for k in stats}))
        for group,arm in actors.items():
            for name,act in arm.items():
                memo=stats['host'][group]['notes'][name]
                if group=='clean':
                    self.assertEqual(memo['entries'],0)
                    self.assertEqual(memo['certificate'],[0.,0.,0.])
                self.assertGreaterEqual(memo['certificate'][0],0.)
                self.assertLessEqual(memo['certificate'][0],memo['certificate'][1])
    def test_pooled(self):
        results=self.data['results']
        self.assertEqual(len(results),59)
        for arm,item in results.items():
            tag,mode,method=arm.split('/')
            if tag=='clean' or method=='adapter':
                self.assertEqual(item['diagnostics'][:3],[0,0,0])
            for key in ['own','independent']:
                j,r,c,n,b,h,read,repair,submit=item[key]
                self.assertAlmostEqual(j,r-.25*c-.01*n,places=11)
                self.assertAlmostEqual(r,2*h-submit-b,places=11)
                self.assertTrue(0<=read<=3 and 0<=repair<=3 and 1<=n<=7)
                for other in ['zero','solve']:
                    k=tag+'/'+mode+'/'+other
                    diff=item[key+'_vs_'+other]
                    self.assertAlmostEqual(diff[0],j-results[k][key][0],places=11)
                    self.assertTrue(diff[1]<=diff[2])
    def test_behavior(self):
        proof=json.loads((HERE/'behavior.json').read_bytes())
        self.assertEqual(self.data['worlds'],proof['worlds'])
        self.assertEqual(self.data['seal'],proof['seal'])
        self.assertEqual(proof['source'],sha((HERE/'behavior.py').read_bytes()))
        self.assertEqual(proof['policy'],sha((HERE/'BEHAVIOR.md').read_bytes()))
        self.assertEqual(proof['interval'],sha((runner.prepare.PROTECT/'margin.py').read_bytes()))
        self.assertEqual(len(proof['proof']),7)
        self.assertEqual(sum(x['states'] for x in proof['proof'].values()),23452)
        self.assertTrue(all(x['uncertified']==0 for x in proof['proof'].values()))
        for k,values in proof['proof'].items():
            for method in ['nag4096','adam4096']:
                self.assertIn(method,values['proved'])
                self.assertIn(method,values['machine_plan_agreement'])
            if values['uncertified']:
                self.assertEqual(values['proved'],[])
            for method in values['proved']:
                self.assertLess(values['distance2'][method],values['radius2'])
            for method in ALL:
                changed=self.data['results'][k+'/'+method]['diagnostics'][3]
                self.assertEqual(changed==0,method in values['machine_plan_agreement'])
    def test_tables(self):
        self.assertEqual((HERE/'TABLES.md').read_text(),tables.render(self.r,self.data))

if __name__=='__main__':
    unittest.main()
