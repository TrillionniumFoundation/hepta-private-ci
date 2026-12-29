from pathlib import Path
import runpy,json,unittest
m=runpy.run_path(str(Path(__file__).with_name('verify.py')))
class Evidence(unittest.TestCase):
    def test_valid(self):
        r=m['verify'](m['load']())
        self.assertEqual(r['stock_matching_markers'],65)
        self.assertFalse(r['production'] or r['external_adoption'])
    def test_required_records(self):
        for path,field in [('compat-cli_only_166-raw.json','bootstrap.json'),('replica-cli_only_166-raw.json','task-3.json'),('linked169.json','report'),('registry.json','sha2-0.10.9'),('registry.json','sha2-0.11.1')]:
            with self.subTest(field=field):
                d=m['load']()
                v=json.loads(d[path])
                del v[field]
                d[path]=json.dumps(v)
                with self.assertRaises(ValueError):m['verify'](d)
    def test_required_outputs(self):
        for i in range(7):
            with self.subTest(i=i):
                d=m['load']()
                c=json.loads(d['text162.json'])
                c['cal']['task-'+str(i)+'.json'][1]=''
                d['text162.json']=json.dumps(c)
                with self.assertRaisesRegex(ValueError,'exact CLI'):m['verify'](d)
if __name__=='__main__':unittest.main()
