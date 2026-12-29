"""Positive offline replay tests. No subprocess, numeric model execution or remote host."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify as v
from receiver import Snapshot

SOURCE = Path(sys.argv.pop(1)).resolve() if len(sys.argv)>1 and not sys.argv[1].startswith('-') else None


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files, cls.prov = v.inputs()
        cls.jobs = v.envelope(cls.files)
        cls.numeric, cls.rows, cls.models, cls.features = v.frozen(cls.files, cls.prov, cls.jobs)
        cls.frames, cls.traffic = v.pieces(cls.files, cls.prov, cls.jobs, cls.rows)

    def test_frozen_replay_never_predicts(self):
        with patch.object(Snapshot, 'top1', side_effect=AssertionError('unexpected inference')):
            result = v.audit(self.files, self.prov)
        self.assertEqual(result, json.loads((HERE/'verified.json').read_bytes()))

    def test_cloud_and_local_scopes(self):
        self.assertEqual(len(self.jobs), 11)
        self.assertEqual({k: d['status'] for k,d in self.numeric['plans'].items()},
                         {'colab':'NO_READY_ACCOUNT','kaggle':'NO_READY_ACCOUNT'})
        self.assertEqual({k: d['flags'] for k,d in self.numeric['fixed'].items()},
                         {'rog':['-IB','-IBO'],'desktop':['-IB','-IBO']})
        self.assertEqual(self.numeric['equal'], 3 * self.numeric['public_rows'])
        self.assertEqual(self.numeric['distinct_vectors'], 271)
        changed = dict(self.jobs)
        changed['rog-s156fixed'] = changed['rog-s156fixed'].replace('run 1 0 ', 'run 1 1 ')
        with self.assertRaisesRegex(ValueError,'fixed runs'):
            v.frozen(self.files, self.prov, changed)

    def test_frozen_host_receipts(self):
        key = 'logs/rog-s159seed-succeeded.json'
        job = json.loads(self.files[key])
        job['exit'] = 1
        with self.assertRaisesRegex(ValueError,'H job state'):
            v.envelope({**self.files, key:json.dumps(job).encode()})

    def test_role_bytes_and_request_count(self):
        self.assertEqual((self.traffic['jobs'], self.traffic['requests']), (6,9))
        self.assertEqual(self.traffic['bytes'], 3*1835)
        self.assertEqual(self.traffic['bytes']-self.traffic['payload'], 9*40)
        self.assertEqual(self.traffic['per_host_framed'], {'rog':2968,'desktop':2537})
        for role, expected in zip(v.ROLES,('desktop','rog','desktop'),strict=True):
            self.assertEqual([d['host']==expected for d in self.frames[role]], [True,False,True])

    def test_forwarder_retains_order_and_source(self):
        key = 'relative156/fetch2.json'
        records = json.loads(self.files[key])
        records[0]['host']='rog'
        with self.assertRaisesRegex(ValueError,'forwarded records'):
            v.pieces({**self.files,key:json.dumps(records).encode()},self.prov,self.jobs,self.rows)

    def test_process_counts_and_nonnumeric_replay(self):
        q = v.replay(self.files,self.rows,self.models,self.features,self.frames)
        self.assertEqual([q['launches'],q['distinct_pid_numbers'],q['repeated_pid_numbers']], [32,18,14])
        self.assertEqual(q['operations'],dict(read=14, part=9, switch=9))
        self.assertEqual(q['explicit_reads'],dict(TOP1=8, RESTORE=6))
        self.assertEqual(q['transitions'],[[i,'TOP1' if k<6 else 'RESTORE',k]
                                        for k,i in enumerate((0,1,2,1,2,2,1,0,2),start=1)])

    def test_exact_journal(self):
        key = 'relative156/original/journal.jsonl'
        old = self.files[key]
        for variant, why in [(old.split(b'\n',1)[1], 'process journal count'),
                             (old.replace(b'"code": 0',b'"code": 1',1),'journal exit'),
                             (old.replace(b'"request_sha256": "',b'"request_sha256": "0',1),'caller input')]:
            with self.assertRaisesRegex(ValueError,why):
                v.replay({**self.files,key:variant},self.rows,self.models,self.features,self.frames)

    def test_original_and_request_bindings(self):
        changed = deepcopy(self.models)
        changed[2] = changed[1]
        with self.assertRaisesRegex(ValueError,'original bytes'):
            v.replay(self.files,self.rows,changed,self.features,self.frames)
        with self.assertRaisesRegex(ValueError,'caller input'):
            v.replay(self.files,self.rows,self.models,self.features[::-1],self.frames)

    def test_exact_extract_to_empty_directory_only(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/'new'
            v.extract(folder,self.files)
            self.assertEqual({f.relative_to(folder).as_posix(): f.read_bytes()
                              for f in folder.rglob('*') if f.is_file()}, self.files)
            with self.assertRaises(FileExistsError):
                v.extract(folder,self.files)

    @unittest.skipUnless(SOURCE,'supply original stage96 for runner bindings')
    def test_source_bundle(self):
        self.assertEqual(v.inputs(SOURCE), (self.files,self.prov))


if __name__ == '__main__':
    unittest.main()
