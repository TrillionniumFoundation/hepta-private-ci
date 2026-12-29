"""Scope and completeness checks on in-memory copies only."""
import unittest, runpy
from pathlib import Path

m=runpy.run_path(str(Path(__file__).with_name('replay.py')))
a,b='native115stock','native162stock'
class Replay(unittest.TestCase):
    def test_inventories(self):
        d=m['verify'](*m['inputs']())
        self.assertEqual((14,64,3),(d['identical_call_outputs_per_session'],d['equal_raw_markers'],d['recomputed_bindings_per_session']))
        self.assertFalse(d['production'] or d['prefix_recovered'] or d['external_adoption'])
    def test_omission(self):
        for k in m['actions']():
            with self.subTest(k=k):
                v=m['inputs']()
                del v[1]['cal'][k+'.json']
                with self.assertRaisesRegex(ValueError,'calibration inventory'):m['verify'](*v)
    def test_scope(self):
        edits=[lambda v:v[1]['cal'].update(extra=[]),
               lambda v:v[1].update(extra={}),
               lambda v:v[4]['markers'].pop(),
               lambda v:v[0][b]['rows'].pop(),
               lambda v:v[0][a]['headers'].pop('bootstrap.json'),
               lambda v:v[0][a]['fields'].pop('next_binding'),
               lambda v:v[0][b].update(tag=v[0][a]['tag']),
               lambda v:v[2]['receiver']['commands'].pop('after-task'),
               lambda v:v[2]['phases'].update(prefix_recovered=True),
               lambda v:v[3]['receiver']['linked'].update(external_adoption=True)]
        for i,edit in enumerate(edits):
            with self.subTest(case=i):
                v=m['inputs']()
                edit(v)
                with self.assertRaises(ValueError):m['verify'](*v)
    def test_sessions(self):
        w=m['inputs']()
        r=[m['reconstruct'](w[0][k]['tag'],w[1]['cal']) for k in (a,b)]
        self.assertEqual(r[0]['outputs'],r[1]['outputs'])
        for k in ['next_binding','resume_binding','response_binding']:
            self.assertNotEqual(r[0][k],r[1][k])
if __name__=='__main__':unittest.main()
