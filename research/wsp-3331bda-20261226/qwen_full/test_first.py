import unittest,json
from first import Path,sha,pack,ARMS,PIN
D=Path(__file__).resolve().parent

class First(unittest.TestCase):
    def test_bound(self):
        a=json.loads((D/'first.json').read_bytes())
        self.assertEqual(a['code'],sha((D/'first.py').read_bytes()))
        self.assertEqual(a['config']['probe'],sha((D/'probe.py').read_bytes()))
        self.assertEqual(a['config']['meta']['tasks'],PIN)
        self.assertEqual(a['seal'],'8f5ff088847da1d4f27434cc16c7858b5095407a5488f7097459e5459478a347')
        self.assertEqual(len(a['inputs']),8)
        self.assertEqual(a['config']['meta'],json.loads((D/'smoke.json').read_bytes())['loaded'])
        for arm in ARMS:
            t=a['next'][arm]
            for field in ['correct','top1','nll']:
                total=sum(x[field] for k,x in t.items() if k!='all')
                self.assertAlmostEqual(total/(4 if field=='nll' else 1),t['all'][field],12)
                if field!='nll':self.assertEqual(total,22 if arm=='base' else 21)
            if arm=='base':continue
            for p in a['paired'].values():
                self.assertEqual(p[arm],dict(both=21,gain=0,loss=1,neither=18))
        w=a['weights']
        self.assertEqual(w['both'],[w['lower'][0],w['upper'][1]])
        self.assertEqual(w['base'],[w['upper'][0],w['lower'][1]])
if __name__=='__main__':unittest.main()
