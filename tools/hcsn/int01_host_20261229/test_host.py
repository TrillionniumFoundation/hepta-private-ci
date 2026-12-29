"""Negative controls for physical binds and the typed owner replay study."""
from copy import deepcopy
from pathlib import Path
import json
import os
import unittest

from normalize import SIZES,canonical,sha,validate,evidence
from hostbundle import OUT
from verify_host import verify,source,assess
from compare_fixed import compare

REPO=Path(os.environ.get('INT_REPO',OUT.parents[1]))
EARLY=os.environ.get('INT_EARLY')
LATER=os.environ.get('INT_LATER')


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tree=source()
        cls.stream,cls.pins=evidence(REPO,SIZES)
        cls.orig=json.loads((REPO/'research/hcsn_physical_frames_20261229/0.1B.json').read_bytes())
        cls.host=json.loads((OUT/'HOST.json').read_bytes())

    def test_archive(self):
        self.assertEqual(assess(REPO),json.loads((OUT/'CHECK.json').read_bytes()))

    @unittest.skipUnless(EARLY,'requires the original main codex-rs')
    def test_install_variants(self):
        self.assertEqual(source(Path(EARLY)),self.tree)

    @unittest.skipUnless(EARLY and LATER,'requires original and current Git byte snapshots')
    def test_upstream_difference(self):
        self.assertEqual(compare(Path(EARLY),Path(LATER)),json.loads((OUT/'COMPARE.json').read_bytes()))

    def test_no_manifest_substitution(self):
        for k in ['weights_sha256','seven_heads_sha256','patch_sha256','start_state']:
            altered=deepcopy(self.orig)
            rec=altered['generations'][1]
            rec[k]='0'*64
            rec['manifest_sha256']=sha(canonical({name:v for name,v in rec.items()
                                                 if name not in ('manifest_sha256','steps')}))
            self.assertRaises(ValueError,validate,REPO,altered)

    def test_order_is_role_bound(self):
        altered=deepcopy(self.orig)
        altered['physical'][4],altered['physical'][5]=altered['physical'][5],altered['physical'][4]
        self.assertRaises(ValueError,validate,REPO,altered)

    def test_only_original_prediction(self):
        for key in ['input_q24','drive_q24','prediction_q24','forecast_q24','scores_q24']:
            altered=deepcopy(self.orig)
            altered['generations'][1]['steps'][0][key][0]^=1
            self.assertRaises(ValueError,validate,REPO,altered)

    def test_cost_presence(self):
        for key in ['latency_micros','observed_memory_bytes','process_peak_bytes']:
            altered=deepcopy(self.orig)
            altered['generations'][0]['steps'][0][key]=0
            self.assertRaises(ValueError,validate,REPO,altered)

    def test_no_gain_or_network_claim(self):
        for key,value in [('actual_forwards_in_consumer',1),('persistence_qualification',True)]:
            altered=deepcopy(self.host)
            altered['diagnostics'][key]=value
            self.assertRaises(ValueError,verify,altered,self.tree,self.stream,self.pins)

    def test_exact_scope(self):
        for key,value in [('passed',333),('filtered',0),('tree_count',179),('activation',True),('failed',1)]:
            altered=dict(self.host)
            altered[key]=value
            self.assertRaises(ValueError,verify,altered,self.tree,self.stream,self.pins)

    def test_exact_replay(self):
        for key,value in [('fresh',13),('readback',0),('parent','0'*64),('heads','0'*64),('cross_open_rejected',False),
                          ('new_kernel_state',False),('real_forwards_in_consumer',1),('checkpoints',['0'*64]*7)]:
            altered=deepcopy(self.host)
            altered['diagnostics']['observed']['records'][0]['generations'][1][key]=value
            self.assertRaises(ValueError,verify,altered,self.tree,self.stream,self.pins)


if __name__=='__main__':
    unittest.main()
