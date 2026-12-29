"""Arithmetic, anonymized historical-row linkage, and opt-in local source checks only."""
from itertools import combinations
import json
from pathlib import Path
import runpy
import sys
import unittest

HERE=Path(__file__).resolve().parent
ROOT=Path(sys.argv.pop(1)).resolve() if len(sys.argv)>1 and not sys.argv[1].startswith('-') else None
E=runpy.run_path(str(HERE/'evaluate.py'))
L=runpy.run_path(str(HERE/'lineage.py'))
D=E['read']()
S=E['summarize'](D)


class History(unittest.TestCase):
    def test_recompute(self):
        self.assertEqual(json.dumps(S,indent=2,sort_keys=True)+'\n',(HERE/'results.json').read_text())
        self.assertEqual(L['status'](),json.loads((HERE/'hold.json').read_text()))

    def test_overlap(self):
        c=S['consumer']
        self.assertEqual(c['count_bag_sizes'],{1:183,2:2,3:1})
        self.assertEqual(sum(k*v for k,v in c['count_bag_sizes'].items()),190)
        self.assertEqual(c['recorded']['cells'],[118,1,7,64])
        self.assertEqual(c['calibrated_expert2']['right'],120)
        self.assertIsNone(c['overlap']['archive81']['bag'])
        self.assertTrue(all(v['text_sha256']['rows']==0 for v in c['overlap'].values()))

    def test_transitions(self):
        t=S['code_test']
        for arm,key in [('quadratic','left'),('lexical','right')]:
            for i,j in [(1,2),(2,3),(1,3)]:
                row=t[f'by_position_{i}_to_{j}']['by_arm'][arm]
                self.assertEqual(sum(row.values()),546)
                self.assertEqual(row['lost']+row['retained_right'],t['by_generation'][i-1][key])
                self.assertEqual(row['gained']+row['retained_right'],t['by_generation'][j-1][key])
        self.assertEqual(t['all_three_both_wrong_at_same_position'],68)
        self.assertEqual(t['file']['if_only_group_totals_known']['both'],[347,413])

    def test_marginal_bound_small_integers(self):
        for size in range(1,9):
            for x in range(size+1):
                for y in range(size+1):
                    possible={len(set(range(x))&set(b)) for b in combinations(range(size),y)}
                    lo,hi=E['bounds']([(size,x,y)])['both']
                    self.assertEqual(set(range(lo,hi+1)),possible)

    @unittest.skipUnless(ROOT,'optional local archives')
    def test_full_archives(self):
        self.assertEqual(D,runpy.run_path(str(HERE/'project.py'))['get'](ROOT))


class Linkage(unittest.TestCase):
    def setUp(self):
        # Frozen historical tags and existing success bits. No invented tasks, labels or prospective receipts.
        first=D['first']
        self.ids={str(i):row[2] for i,row in enumerate(first['rows'])}
        self.y={a:{str(i):row[1][first['arms'].index(a)] for i,row in enumerate(first['rows'])}
                for a in ('original','expert1')}
        self.z={a:{i:dict(id=self.ids[i],claim=L['commit']('runs',a,self.ids[i],v)) for i,v in ys.items()}
                for a,ys in self.y.items()}

    def check(self):
        return L['compare'](self.ids,self.y,self.z,'runs')

    def test_exact_match_even_if_transport_reorders_map(self):
        self.z['original']=dict(reversed(list(self.z['original'].items())))
        self.assertEqual(self.check(),380)

    def test_same_file_same_hit_different_task(self):
        rows=D['first']['rows']
        i,j=next((str(i),str(j)) for i,j in combinations(range(len(rows)),2)
                 if rows[i][0]==rows[j][0] and self.y['original'][str(i)]==self.y['original'][str(j)])
        m=self.z['original']
        m[i],m[j]=m[j],m[i]
        with self.assertRaisesRegex(ValueError,'TASK_ALIGNMENT'):
            self.check()

    def test_omitted_return_not_backfilled(self):
        self.z['original'].pop('0')
        with self.assertRaisesRegex(ValueError,'SLOT_SET'):
            self.check()
        self.y['original'].pop('0')
        self.assertEqual(self.check(),379)
        self.assertEqual(2*len(self.ids)-self.check(),1)

    def test_unrecorded_arm(self):
        self.z.pop('expert1')
        with self.assertRaisesRegex(ValueError,'CHANNEL_SET'):
            self.check()

    def test_relabel_arm(self):
        self.z['original']=self.z['expert1']
        with self.assertRaisesRegex(ValueError,'OUTPUT_ALIGNMENT'):
            self.check()

    def test_choice_drift(self):
        i=next(k for k,v in self.y['original'].items() if v!=self.y['expert1'][k])
        self.y['original'][i]=self.y['expert1'][i]
        with self.assertRaisesRegex(ValueError,'OUTPUT_ALIGNMENT'):
            self.check()

    def test_past_exposure(self):
        with self.assertRaisesRegex(ValueError,'PREVIOUSLY_OBSERVED_COMMIT'):
            L['roster'](None,{'phase63':{'commit':'878b8f9bbdd03b642ff9745283126232fa83210e'}},L['history']())

    def test_labels_need_nonce(self):
        with self.assertRaises(ValueError):
            L['commit']('labels','label',self.ids['0'],None)

    def test_no_update(self):
        self.assertEqual(L['status']()['decision'],'NO_UPDATE')
        self.assertEqual(len(L['history']()),17)
        with self.assertRaisesRegex(ValueError,'STAGE_MISMATCH'):
            L['bind'](None,{'step':'score'},None,'intake')

    @unittest.skipUnless(ROOT,'optional frozen stage7 engine')
    def test_native_status_is_not_intake(self):
        h=L['engine'](ROOT/'stage7/prereg')
        status=h['status']()
        self.assertEqual(status['new_clusters'],0)
        self.assertEqual(status['decision'],'NO_UPDATE')
        self.assertTrue(h['OLD']['commit']<=L['history']())
        with self.assertRaises(ValueError):
            h['chain']([])
        with self.assertRaisesRegex(ValueError,'DUPLICATE_JSON_KEY'):
            h['strict']('{"first":0,"first":0}')


if __name__=='__main__':
    unittest.main()
