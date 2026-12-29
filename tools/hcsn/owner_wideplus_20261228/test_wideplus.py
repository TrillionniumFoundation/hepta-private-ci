"""Offline tests. No model training, user authority or synthetic process receipts."""
import copy
import errno
from unittest.mock import patch
import json
import os
from pathlib import Path
import tempfile
import unittest

from pack import REPO, SIZES, formulate, suffix
from verify import check, physical_gates, REPORT, NAMES
from contrast import compare
import capacity
from oracle import raw_digest

SUFFIX={
 '0.1B':'c1826be2178e78b762bdf4c93a45ac2166ad2eda3ce20cafe87e723482182443',
 '0.5B':'3baff8aa32a8a3ee6665c673488f51b73bae2247374d49368caadabfd35826d8',
 '1B':'568655e4c00e4088e9c1040a66b24263055820e1f43f6513a2eef92543e2981e'
}


class Capacity(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.proc=proc=Path(tmp.name)/'proc'
        self.fs=fs=proc.parent/'fs'
        (proc/'self').mkdir(parents=True)
        (fs/'x').mkdir(parents=True)
        (proc/'meminfo').write_text('MemAvailable: 200000 kB\n')
        (proc/'self/cgroup').write_text('0::/x\n')
        for folder,limit,now in [(fs,4000,3000),(fs/'x',5000,1700)]:
            (folder/'memory.max').write_text(str(limit))
            (folder/'memory.current').write_text(str(now))
            (folder/'memory.high').write_text('max')

    def test_parent_limit(self):
        self.assertEqual(capacity.free_budget(self.proc,self.fs),(204800000,1000,2))

    def test_high(self):
        (self.fs/'x/memory.high').write_text('1705')
        self.assertEqual(capacity.free_budget(self.proc,self.fs)[1],5)

    def test_host_only_rejected(self):
        (self.proc/'self/cgroup').write_text('')
        self.assertRaises(ValueError,capacity.free_budget,self.proc,self.fs)

    def test_missing_child(self):
        (self.proc/'self/cgroup').write_text('0::/absent\n')
        self.assertRaises(ValueError,capacity.free_budget,self.proc,self.fs)

    def test_legacy(self):
        (self.proc/'self/cgroup').write_text('0::/x\n4:memory:/\n')
        folder=self.fs/'memory'
        folder.mkdir()
        (folder/'memory.limit_in_bytes').write_text('1000')
        (folder/'memory.usage_in_bytes').write_text('850')
        self.assertEqual(capacity.free_budget(self.proc,self.fs)[1:],(150,1))

    def test_unlimited_visible(self):
        for loc in (self.fs,self.fs/'x'):
            (loc/'memory.max').write_text('max')
        self.assertEqual(capacity.free_budget(self.proc,self.fs)[1:],(None,2))

    def test_lock_error_propagates(self):
        # Pure ordering control. The test runner may prohibit even abstract AF_UNIX sockets.
        with patch.object(capacity.socket,'socket') as factory:
            bind=factory.return_value.__enter__.return_value.bind
            bind.side_effect=OSError(errno.EADDRINUSE,'busy')
            with self.assertRaises(OSError) as caught:
                capacity.isolated('1B',[],None,{})
            self.assertEqual(caught.exception.errno,errno.EADDRINUSE)
            bind.assert_called_once_with(b'\x00hcsn-local-owner-wal-single-width-v1')

    def test_duplicate_or_missing_profile(self):
        with patch.object(capacity.socket,'socket'):
            for entries in ([],[{'size':'0.5B'}],[{'size':'1B'},{'size':'1B'}]):
                self.assertRaises(ValueError,capacity.isolated,'1B',entries,None,{})

    def test_deny_if_below_limit(self):
        weight=100824092*4
        records=[]
        for name,f in zip(('before-build','before-weights','first','recovery'),(2,2,1,1)):
            need=(1<<30)+f*weight
            records.append(dict(stage=name,visible=1,host=need,required=need,group=need))
        physical_gates(records,weight,False)
        for name in ('host','group'):
            modified=copy.deepcopy(records)
            modified[-1][name]-=1
            self.assertRaises(ValueError,physical_gates,modified,weight,False)


@unittest.skipUnless(os.environ.get('WIDEPLUS_MODELS'),'requires external physical tensors')
class Physical(unittest.TestCase):
    def setUp(self):
        self.models=Path(os.environ['WIDEPLUS_MODELS'])

    def test_assembly(self):
        for name in SIZES:
            src,ns,prefixes=formulate(name,self.models)
            body=suffix(src,name)
            compile(body,'portable suffix','exec')
            self.assertEqual(raw_digest(body).hex(),SUFFIX[name])
            self.assertEqual(len(set(prefixes)),16)
            self.assertEqual(prefixes[-1],ns['evidence']['calculated_journal'])
            self.assertEqual(ns['WEIGHT_BYTES'],json.loads((REPORT/'PHYSICAL.json').read_bytes())[name]['physical_weight_bytes'])

    def test_aggregate(self):
        from summary import collect
        self.assertEqual(collect(),json.loads((REPORT/'SUMMARY.json').read_bytes()))

    def test_controls(self):
        numeric=compare(self.models)
        self.assertEqual(numeric,json.loads((REPORT/'CONTRAST.json').read_text()))
        self.assertEqual(numeric['summary']['held']['prediction']['diverged'],8)
        self.assertEqual(numeric['summary']['reset']['activation']['diverged'],8)


    def test_digest_anchored_words(self):
        for mode in ('WIDE','BRIDGE','HALF','ONE'):
            full=json.loads((REPORT/(mode+'_FULL.json')).read_bytes())
            results=REPO/'research/hcsn_owner_wal_20261228/WIDE.json' if mode=='WIDE' else REPORT/(mode+'.json')
            original=json.loads(results.read_bytes())
            self.assertTrue(full['passed'])
            for key in ('frames_matching','intents_matching','prefixes_matching'):
                self.assertEqual(full[key],list(range(1,17)))
            self.assertEqual(full['logits_q24'],original['logits'])
            self.assertEqual(full['lag_q24'],original['lag'])
            if mode=='BRIDGE':
                self.assertEqual(full['hidden_q24'],original['hidden'])

    @unittest.skipUnless(os.environ.get('WIDEPLUS_SUPPLEMENT'),'requires installed first-layer edit')
    def test_cold(self):
        from gap_test import test_gap
        self.assertEqual(test_gap(self.models,Path(os.environ['WIDEPLUS_SUPPLEMENT'])),
                         json.loads((REPORT/'GAP.json').read_bytes()))

    @unittest.skipUnless(os.environ.get('WIDEPLUS_SUPPLEMENT'),'requires installed first-layer edit')
    def test_full_rebuild(self):
        from whole import check_all
        for mode in ('WIDE','BRIDGE','HALF','ONE'):
            result=REPO/'research/hcsn_owner_wal_20261228/WIDE.json' if mode=='WIDE' else REPORT/(mode+'.json')
            fresh=check_all(mode,self.models,Path(os.environ['WIDEPLUS_SUPPLEMENT']),json.loads(result.read_bytes()))
            self.assertTrue(fresh['passed'])
            self.assertEqual(fresh,json.loads((REPORT/(mode+'_FULL.json')).read_bytes()))

    @unittest.skipUnless(os.environ.get('WIDEPLUS_AGENT') and os.environ.get('WIDEPLUS_NEURON'),'requires Rust sources')
    def test_real_receipts(self):
        agent=Path(os.environ['WIDEPLUS_AGENT'])
        neuron=Path(os.environ['WIDEPLUS_NEURON'])
        for size in SIZES:
            record=json.loads((REPORT/(NAMES[size]+'.json')).read_bytes())
            proof=check(size,record,agent,neuron,self.models)
            self.assertEqual(proof,json.loads((REPORT/(NAMES[size]+'_CHECK.json')).read_bytes()))
            for key in ('anchor','journal','calls'):
                bad=copy.deepcopy(record)
                bad['committed'][8][key]=999 if key=='calls' else '00'*32
                self.assertRaises(ValueError,check,size,bad,agent,neuron,self.models)
            for key in ('weights','identities') if size=='0.1B' else ('logits','lag'):
                bad=copy.deepcopy(record)
                bad[key]='00'*32
                self.assertRaises(ValueError,check,size,bad,agent,neuron,self.models)


if __name__=='__main__':
    unittest.main()
