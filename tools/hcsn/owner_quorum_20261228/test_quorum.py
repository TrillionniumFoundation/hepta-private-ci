"""No network, listener or authority. All recreated cases use fresh local directories."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from prepare import profile,REPORT,confirm,parse
from transcript import messages,transcript
from stress import evaluate,challenge
from witness import request,record,enroll,compare,tag


class Receipts(unittest.TestCase):
    def setUp(self):
        self.p=profile()
        (self.a,self.x),(self.b,self.y)=messages()

    def test_reconstructed_programs(self):
        self.assertEqual(transcript(),parse(REPORT/'TRANSCRIPT.json'))

    def test_binding(self):
        for q,r in ((self.a,self.x),(self.b,self.y)):
            for field in ('tip','stream','seq','query','challenge','ticket','session','status'):
                modified=deepcopy(r)
                modified['answer'][field]='00'*32
                self.assertRaises(ValueError,confirm,self.p,q,modified)

    def test_wrong_query(self):
        q=dict(self.b,challenge=self.a['challenge'])
        self.assertRaises(ValueError,confirm,self.p,q,self.y)
        for key in ('ticket','session','tip','scope'):
            self.assertRaises(ValueError,confirm,self.p,dict(self.b,**{key:'ff'*32}),self.y)

    def test_temporary_removal_report(self):
        self.assertRaises(ValueError,confirm,self.p,self.b,dict(self.y,temporary_directory_removed=False))


class Ledger(unittest.TestCase):
    def setUp(self):
        self.p=profile()
        tmp=tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)/'cold'
        self.session=challenge('test')
        self.q=request(self.p,self.session,challenge('experiment'),challenge('attempt'))
        enroll(self.folder,self.p,self.session)

    def test_monotone_exactly_one(self):
        first=compare(self.folder,self.p,self.session,self.q)
        repeated=compare(self.folder,self.p,self.session,self.q)
        self.assertEqual((first['status'],repeated['status']),('stored','already'))
        self.assertEqual(first['tip'],repeated['tip'])

    def test_missing_ledger(self):
        (self.folder/'8.json').unlink()
        self.assertRaises(FileNotFoundError,compare,self.folder,self.p,self.session,self.q)
        self.assertFalse((self.folder/'9.json').exists())

    def test_bad_predecessor_or_payload(self):
        for field in ('stream','session','seq','version','ticket','predecessor','authorization','next'):
            bad=deepcopy(self.q)
            bad['candidate'][field]='unknown'
            self.assertRaises(ValueError,compare,self.folder,self.p,self.session,bad)
            self.assertFalse((self.folder/'9.json').exists())

    def test_reenrollment(self):
        self.assertRaises(FileExistsError,enroll,self.folder,self.p,self.session)

    def test_lost_reply_race(self):
        modified=request(self.p,self.session,challenge('second'),challenge('reply'))
        compare(self.folder,self.p,self.session,self.q)
        self.assertEqual(compare(self.folder,self.p,self.session,modified)['status'],'conflict')
        self.assertEqual(compare(self.folder,self.p,self.session,self.q)['status'],'already')

    def test_repeat_stress(self):
        self.assertEqual(evaluate(Path.cwd()),parse(REPORT/'STRESS.json'))


@unittest.skipUnless(os.environ.get('QUORUM_MODELS') and os.environ.get('QUORUM_SUPPLEMENT'),'requires F32 tensors')
class Physical(unittest.TestCase):
    def test_rebuild_and_rollback(self):
        import replay
        r=replay.evaluate(Path.cwd(),Path(os.environ['QUORUM_MODELS']),Path(os.environ['QUORUM_SUPPLEMENT']))
        self.assertEqual(r,parse(REPORT/'REPLAY.json'))
        self.assertEqual(r['remote_replies']['after_local_rollback'],'repair-only')
        self.assertEqual(r['isolated_controls']['all_three_reverted'],'recorded')


if __name__=='__main__':
    unittest.main()
