"""In-memory arithmetic and evidence replay checks, without executing tests on a host."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('offline129',ROOT/'verify.py')
v=importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original,cls.seal=v.unpack('rog')
        cls.report=v.audit(cls.original)

    def test_inner_rc101_preserved(self):
        k='base-original.log'
        with self.assertRaises(ValueError):
            v.status(self.original['files'][k],v.SEL,101,self.original['bins']['base']['count'])
        rows=deepcopy(self.report['attempts'])
        rows['paired129-0A']['rc']=101
        pair=v.schedule('rog','paired129',rows)
        self.assertEqual(pair['successful_pairs'],3)
        self.assertEqual(pair['arms']['A']['n'],4)
        self.assertEqual(pair['arms']['A']['fail_count'],1)
        self.assertIsNone(pair['pairs'][0]['A_minus_B_ns_if_both_ok'])

    def test_all_failed_is_not_latency(self):
        rows=deepcopy(self.report['attempts'])
        for key,item in rows.items():
            if key.startswith('paired129-'):
                item['rc']=101
        got=v.schedule('rog','paired129',rows)
        self.assertEqual(got['successful_pairs'],0)
        self.assertIsNone(got['median_paired_ns'])
        for arm in got['arms'].values():
            self.assertEqual(arm['fail_count'],4)
            self.assertIsNone(arm['median_ok_outer_ns'])

    def test_presence_of_nonempty_window(self):
        d=deepcopy(self.original)
        d['files']['trace2-original.log']=d['files']['trace2-original.log'].split('CRP120 n=128')[0]
        with self.assertRaises(ValueError):
            v.trace(d,self.report['attempts'],'trace2')

    def test_order(self):
        rows=deepcopy(self.report['attempts'])
        rows['paired129-0A']=rows.pop('paired129-0A')
        with self.assertRaises(ValueError):
            v.schedule('rog','paired129',rows)

    def test_effect_sizes(self):
        schedule=self.report['paired129']
        self.assertEqual(schedule['successful_pairs'],4)
        self.assertEqual(schedule['median_paired_ns'],1929314572.5)
        self.assertEqual(schedule['arms']['B']['median_ok_outer_ns'],2093051051.0)
        self.assertEqual(schedule['arms']['A']['median_ok_outer_ns'],4047192555.0)
        self.assertNotEqual(schedule['median_paired_ns'],
            schedule['arms']['A']['median_ok_outer_ns']-schedule['arms']['B']['median_ok_outer_ns'])

    def test_case_swap(self):
        d=deepcopy(self.original)
        f=d['files']
        f['attempts.jsonl']=f['attempts.jsonl'].replace(v.TESTS[1],v.TESTS[2])
        with self.assertRaises(ValueError):
            v.attempts(d)

    def test_binary_swap(self):
        d=deepcopy(self.original)
        d['bins']['combined']['sha256']=d['bins']['small2']['sha256']
        with self.assertRaises(ValueError):
            v.source(d)

    def test_count_fence(self):
        d=deepcopy(self.original)
        k='trace2-original.log'
        d['files'][k]=d['files'][k].replace('MARK120 cached ','MARK120 committed ',1)
        with self.assertRaises(ValueError):
            v.trace(d,self.report['attempts'],'trace2')

    def test_mark_accounting(self):
        traces=self.report['traces']
        for tag,expected in [('time',[74,145]),('trace1',[18,33]),('trace2',[18,33])]:
            self.assertEqual([w['commit_return_markers'] for w in traces[tag]],expected)
            self.assertEqual([w['cached_markers_only'] for w in traces[tag]],[65,128])
            for w in traces[tag]:
                self.assertEqual(sum(w['step_totals_ns'].values()),w['elapsed_ns'])

    def test_cold_pid_reuse(self):
        d=deepcopy(self.original)
        k='reopen126/steps.jsonl'
        r=v.table(d['files'][k])
        r[1]['pid']=r[0]['pid']
        d['files'][k]='\n'.join(map(json.dumps,r))
        with self.assertRaises(ValueError):
            v.cold(d)

    def test_readback_digest(self):
        d=deepcopy(self.original)
        k='reopen126/steps.jsonl'
        r=v.table(d['files'][k])
        r[1]['after']=None
        d['files'][k]='\n'.join(map(json.dumps,r))
        with self.assertRaises(ValueError):
            v.cold(d)

    def test_actual_desktop(self):
        d,s=v.unpack('desktop')
        v.provenance(d,s)
        r=v.audit(d)
        self.assertEqual(r['combined_pass'],16)
        self.assertEqual(len(r['failures']),13)
        self.assertIsNone(r['earlier_paired'])
        self.assertEqual(r['paired129']['successful_pairs'],0)
        self.assertEqual(len(r['traces']['trace2']),1)
        self.assertFalse(r['traces']['trace2'][0]['returned_from_verify'])
        self.assertEqual([x['rc'] for x in r['reopen126']],[0,0,101,0,0])
        self.assertEqual(r['reopen126'][3]['prefix_groups'],47)
        self.assertEqual(r['reopen126'][3]['changes'],1944)

    def test_cross_machine(self):
        both=json.loads(subprocess.check_output([sys.executable,'-IBO',str(ROOT/'verify.py'),'both']))
        for host in ('desktop','rog'):
            self.assertEqual(both[host],json.loads((ROOT/(host+'-verified.json')).read_bytes())[host])

    def test_origins_and_optimized_replay(self):
        for host in v.ORIGIN:
            for flags in ['-IB','-IBO']:
                b=subprocess.check_output([sys.executable,flags,str(ROOT/'verify.py'),host])
                self.assertEqual(b,(ROOT/(host+'-verified.json')).read_bytes())


if __name__=='__main__':
    unittest.main()
