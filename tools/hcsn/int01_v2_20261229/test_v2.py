"""Mutation tests operating on archived outputs only."""
from pathlib import Path
import copy
import json
import os
import unittest

import verify_v2 as v
import verify_long as sequence


class TemporalV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo=Path(os.environ.get('HCSN_ROOT','.'))
        cls.small=json.loads((v.OUT/'SMALL.log').read_text().split('RESULT ')[1])
        cls.observed=cls.small['diagnostics']['observed']
        cls.ref=v.read(v.job.OUT/'WIDE_SMALL.json')['wide']
        cls.manifest,cls.tree=v.inventory(cls.repo,None,None,None)
        cls.base=v.read(cls.repo/'research/hcsn_int01_host_main_20261229/HOST.json')

    def test_recomputed_archive(self):
        self.assertEqual(v.check(self.repo),v.read(v.OUT/'CHECK.json'))

    def test_source_revision(self):
        for k,bad in [('main','609a143a'),('tree_count',181),('activation',True),('filtered',333),('warnings',1)]:
            with self.subTest(k=k),self.assertRaises(ValueError):
                v.verify_job({**self.small,k:bad},self.tree,self.base,'SMALL',self.manifest['SMALL'])

    def test_trace_carry_and_profile(self):
        for k,bad in [('tau_micros',30001),('dt_micros',999),('monotonic_micros',1000),
                      ('partition',2),('config','a'*64),('checkpoint_before','0'*64),
                      ('prior_q61',['0']*8),('projection_q24',[0]*8),('drive_q24',[0]*8)]:
            x=copy.deepcopy(self.observed)
            x['trace_frames'][2][k]=bad
            with self.subTest(k=k),self.assertRaises(ValueError):
                v.trace_check(x,self.ref)

    def test_sub_lsb_state(self):
        x=copy.deepcopy(self.observed)
        row=x['trace_frames'][2]
        current=int(row['trace_q61'][0])
        self.assertEqual(current//v.F,(current+1)//v.F)
        row['trace_q61'][0]=str(current+1)
        with self.assertRaisesRegex(ValueError,'integer Euler'):
            v.trace_check(x,self.ref)

    def test_no_truncation_toward_negative_infinity(self):
        x=copy.deepcopy(self.observed)
        row=x['trace_frames'][2]
        j=next(i for i,s in enumerate(row['trace_q61']) if int(s)<0 and int(s)%v.F)
        row['projection_q24'][j]=int(row['trace_q61'][j])//v.F
        with self.assertRaisesRegex(ValueError,'toward-zero projection'):
            v.trace_check(x,self.ref)

    def test_no_old_trace_in_fresh_generation(self):
        x=copy.deepcopy(self.observed)
        x['trace_frames'][4]['prior_q61']=x['trace_frames'][2]['trace_q61']
        with self.assertRaisesRegex(ValueError,'fresh lineage'):
            v.trace_check(x,self.ref)

    def test_suite_inventory(self):
        d=json.loads((v.OUT/'HALF.log').read_text().split('RESULT ')[1])['diagnostics']
        self.assertEqual(v.suite(d)['added'],13)
        for name,bad in [('filtered',3),('passed',344),('v2_tests',12),('excluded',[])]:
            x=copy.deepcopy(d)
            x['separate_suite'][name]=bad
            with self.subTest(name=name),self.assertRaises(ValueError):
                v.suite(x)

    def test_compressed_trace(self):
        d=json.loads((v.OUT/'HALF.log').read_text().split('RESULT ')[1])['diagnostics']['observed']
        self.assertEqual(len(v.decode(d)),8)
        with self.assertRaises(ValueError):
            v.decode({**d,'trace_frames_sha256':'f'*64})

    def test_long_profile(self):
        report=sequence.check(self.repo)
        self.assertEqual(report,v.read(v.OUT/'LONG_CHECK.json'))
        self.assertEqual(report['trace']['updated_lanes'],480)
        self.assertEqual(report['trace']['reopens'],64)

    def test_long_transport(self):
        log=json.loads((v.OUT/'LONG.log').read_text().split('RESULT ')[1])
        obs=log['diagnostics']['observed']
        self.assertEqual(sequence.unpack(obs),v.read(v.OUT/'LONG_TRACE.json'))
        with self.assertRaises(ValueError):
            sequence.unpack({**obs,'trace_sha256':'d'*64})

    def test_late_low_bits(self):
        rows=v.read(v.OUT/'LONG_TRACE.json')
        ref=v.read(sequence.WIDE/'SWEEP_SMALL.json')['records']
        row=rows[16]
        row['prior_q61'][0]=str(int(row['prior_q61'][0])+1)
        with self.assertRaisesRegex(ValueError,'reopened predecessor'):
            v.trace_check(dict(trace_reopens=64,old_schema_refusals=4,trace_frames=rows),ref,steps=16)

    def test_abi_signed_output(self):
        raw=(v.OUT/'ABI.jsonl').read_bytes()
        self.assertEqual(v.guard_abi(raw)['events'],96)
        rows=[json.loads(b) for b in raw.splitlines()]
        for offset in [15,23]:
            x=copy.deepcopy(rows)
            target=bytearray.fromhex(x[2]['output_hex'])
            target[offset]^=1
            x[2]['output_hex']=target.hex()
            with self.subTest(offset=offset),self.assertRaises(ValueError):
                v.guard_abi(b'\n'.join(v.job.canonical(z) for z in x))


if __name__=='__main__':
    unittest.main()
