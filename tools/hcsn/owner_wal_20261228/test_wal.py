"""Offline regressions. Set WAL_MODELS to check physical archives as well."""
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest
import zlib

from archive import archive
from lineage import assess
from oracle import Q,nearest,div,raw_digest
from package import HERE, PREVIOUS, load, suffix
from reconcile import REPORT, read_output, unpack, verify_run
from wide_package import wide_suffix
from wide_result import inspect_wide

REPO=Path(os.environ.get('WAL_REPO',HERE.parents[2]))
AGENT=Path(os.environ.get('WAL_AGENT',REPO/'codex-rs/hepta-agentd/src'))
OLDER=Path(os.environ.get('WAL_PREVIOUS',PREVIOUS))
MODELS=os.environ.get('WAL_MODELS')


class WriteAhead(unittest.TestCase):
    def test_rounding(self):
        for a,b in [(1,0),(3,2),(5,2),(7,4),(9,4)]:
            self.assertEqual(nearest(a*Q//2),b)
            self.assertEqual(nearest(-a*Q//2),-b)
        self.assertEqual(div(-7,2),-3)

    def test_suffix(self):
        self.assertEqual(raw_digest(suffix(OLDER)).hex(),'07f7bf7973bf96ab5d8122b2ebe4daa93c3f5b5283d7b158596afa86e78e41cc')

    @unittest.skipUnless(MODELS,'set WAL_MODELS for physical readback')
    def test_checkpoint_archive(self):
        result=archive(REPO,Path(MODELS))
        self.assertEqual(result['steps'],16)
        self.assertEqual(result,read_output(REPORT/'ARCHIVE.json'))

    @unittest.skipUnless(MODELS,'set WAL_MODELS for physical readback')
    def test_large_archives(self):
        old=read_output(REPORT/'LARGE.json')
        for size in ['0.5B','1B']:
            value=archive(REPO,Path(MODELS),size=size)
            self.assertEqual(value,old[size])
            self.assertFalse(value['physical_journal_read'])

    @unittest.skipUnless(MODELS,'set WAL_MODELS for physical readback')
    def test_context_binding(self):
        result=assess(REPO,Path(MODELS))
        json_result=json.loads(json.dumps(result))
        self.assertEqual(json_result,read_output(REPORT/'LINEAGE.json'))
        self.assertEqual((result['bare_pair_same'],result['scoped_pair_same']),(42,0))
        self.assertEqual((result['positions'],result['after_equal']),(176,0))

    def test_wide_suffix(self):
        self.assertEqual(raw_digest(wide_suffix(REPO,OLDER)).hex(),
                         'd4334f14ce5213f18d91e911d164051934f920e307f3867e3c43cc7d53e0d2e6')

    @unittest.skipUnless(MODELS,'set WAL_MODELS to compare all physical anchors')
    def test_wide_anchors(self):
        w=read_output(REPORT/'WIDE.json')
        self.assertEqual(inspect_wide(w,REPO,OLDER,AGENT,Path(MODELS)),
                         read_output(REPORT/'WIDE_CHECK.json'))
        wrong=deepcopy(w)
        wrong['committed'][7]['calls']=1
        with self.assertRaises(ValueError):
            inspect_wide(wrong,REPO,OLDER,AGENT,Path(MODELS))
        wrong=deepcopy(w)
        wrong['committed'][7]['journal']=w['committed'][6]['journal']
        with self.assertRaises(ValueError):
            inspect_wide(wrong,REPO,OLDER,AGENT,Path(MODELS))

    def test_readback(self):
        record=read_output(REPORT/'RUST.json')
        self.assertEqual(verify_run(record,REPO,AGENT,OLDER),read_output(REPORT/'VERIFIED.json'))

    def test_trace_refusals(self):
        w=read_output(REPORT/'RUST.json')
        for key,value in [('activated',True),('original_journals_unchanged',False),
                          ('trace_sha256','0'*64),('final_journal','a'*64),
                          ('archive',w['archive']+'AAAA'),('extra','unexpected')]:
            with self.assertRaises(ValueError):
                verify_run(dict(w,**{key:value}),REPO,AGENT,OLDER)

    def test_reject_mismatched_seal(self):
        ctx=load(OLDER)
        data=read_output(REPORT/'RUST.json')
        packet=unpack(data)['packets'][0]
        core=ctx['header_data'](bytes.fromhex(data['binary']))
        first,shot=ctx['decide'](core,None,1,packet)
        self.assertEqual((len(first['frame']),len(shot)),(432,720))
        for kind in [0,1,2,3,4,5,6]:
            altered=deepcopy(packet)
            if kind==0:
                altered[0]=2
            elif kind<3:
                altered[kind]='00'*32
            elif kind==3:
                altered[kind][0]=9*Q
            elif kind==6:
                altered[kind][0]=0x7f800000
            else:
                altered[kind][0]^=1
            with self.assertRaises(ValueError):
                ctx['decide'](core,None,1,altered)


if __name__=='__main__':
    unittest.main()
