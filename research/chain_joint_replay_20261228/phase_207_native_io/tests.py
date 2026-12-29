"""Offline receipt consistency tests. No remote access or subprocess execution."""
import json
import unittest
import verify as v

class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=v.worker('continue')
    def test_manifest(self):
        v.members()
    def test_recompute(self):
        for name,raw in v.render().items():self.assertEqual(v.read(name),raw)
    def test_controls(self):
        result,x,c,e=v.evaluate()
        v.check_facts(result,x,c,e)
        self.assertEqual(len([t for t in result['trials'][:14]if not t['ai_exit']]),8)
        self.assertEqual([x['ai_exit']for x in result['trials'][18:]],[101,101,0,101])
        self.assertEqual(len([r for r in c if r['role']=='caller'and r['clock']=='reuse']),4)
    def edited(self,a,b):
        self.assertIn(a,self.out)
        with self.assertRaises((KeyError,ValueError)):v.evaluate(self.out.replace(a,b,1))
    def test_roster(self):
        self.edited(v.prior()[0]['roster_sha256'],'0'*64)
    def test_different_volume(self):
        self.edited('placement first-0-before ','placement first-0-before replacement')
    def test_disk_budget(self):
        s=self.out
        row=next(line for line in s.splitlines()if line.startswith('placement first-0-after '))
        self.edited(row,row.rsplit(' ',1)[0]+' 1')
    def test_missing_confirmation(self):
        self.edited('placement first-1-before','placement omitted')
    def test_missing_stage(self):
        self.edited('command first-staged 0','command first-staged 1')
    def test_priority(self):
        self.edited('priority 18 idle 1','priority 18 idle 2')
    def test_output_hash(self):
        line=next(v for v in self.out.splitlines()if v.startswith('native first-4 '))
        self.edited(line.split()[4],'0'*64)
    def test_exit(self):
        self.edited('native first-0 0 ','native first-0 101 ')
    def test_order(self):
        self.edited('native second-0 ','native second-1 ')
    def test_terminal(self):
        self.edited('terminal 0 ','terminal 101 ')
    def test_reuse(self):
        r,x,c,e=v.evaluate()
        c[3]['clock']='cas'
        with self.assertRaises(ValueError):v.check_facts(r,x,c,e)
    def test_omitted_exchange(self):
        r,x,c,e=v.evaluate()
        with self.assertRaises(ValueError):v.check_facts(r,x[:-1],c,e)
    def test_confirmation(self):
        r,x,c,e=v.evaluate()
        c[0]['confirmed']=False
        with self.assertRaises(ValueError):v.check_facts(r,x,c,e)
if __name__=='__main__':unittest.main()
