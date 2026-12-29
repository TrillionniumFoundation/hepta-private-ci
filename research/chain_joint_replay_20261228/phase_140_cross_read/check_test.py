from pathlib import Path
import unittest,sys,copy,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check135 import compare,originals,sha
class Replay(unittest.TestCase):
    def setUp(self):
        self.a,self.b=originals()
    def refused(self):
        with self.assertRaises(ValueError):compare(self.a,self.b)
    def test_base(self):
        v=compare(self.a,self.b)
        self.assertEqual((v['native_selected'],v['independent_selectors'],v['readback_calls']),(28,10,4))
    def test_only_local_readers(self):
        self.a['calls'][2]['reader']='A'
        self.refused()
    def test_process_identity(self):
        self.a['calls'][3]['pid']=self.a['calls'][0]['pid']
        self.refused()
    def test_missing_result(self):
        self.a['calls'].pop()
        self.refused()
    def test_wrong_binary(self):
        self.a['calls'][2]['program']=self.a['calls'][0]['program']
        self.refused()
    def test_readback_totals(self):
        self.a['schemas']['B']['payload'][1]-=1
        self.refused()
    def test_duplicate(self):
        self.a['calls'][2]=self.a['calls'][1]
        self.refused()
    def test_ignore_selection(self):
        v=self.b['joint']
        a=v['journal'].splitlines()
        r=json.loads(a[26])
        self.assertEqual(r['argv'].pop(),'--ignored')
        a[26]=json.dumps(r)
        v['journal']='\n'.join(a)+'\n'
        v['sha256']=sha(v['journal'].encode())
        self.refused()
    def test_unacked_group(self):
        self.a['calls'][4]['events']['READBACK']['funding']=767
        self.refused()
    def test_missing_matched_test(self):
        self.b['A']['logs'].popitem()
        self.refused()
    def test_omitted_build(self):
        t=self.b['directory']['calls.jsonl']
        t['lines']='\n'.join(t['lines'].splitlines()[:-1])+'\n'
        t['sha256']=sha(t['lines'].encode())
        self.refused()
if __name__=='__main__':unittest.main()
