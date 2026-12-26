"""Offline checks, independent of the upstream sample or weight files."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
import tempfile
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import sources
from sources import TASKS, blob_id, sha256
from evaluate import file_sha, score, predict, summarize, BudgetError
from report import reference_boolean, reference_dyck, score_work, check_log
from reproduce import compare


class LogicChecks(unittest.TestCase):
    def test_pins(self):
        meta=json.loads((HERE/'results.json').read_text())
        for name,digest in meta['pins'].items():
            self.assertEqual(file_sha(HERE/name),digest)
        self.assertEqual(blob_id(b''),'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391')
        self.assertEqual(len(sha256(b'example')),64)

    def test_boolean_oracle(self):
        self.assertEqual(reference_boolean('not (True or (False and True)) is'),'False')
        self.assertEqual(reference_boolean('not False and True is'),'True')
        for text in ('call() is','1 is','A and B is','True'):
            with self.assertRaises(ValueError):
                reference_boolean(text)

    def test_stack_oracle(self):
        self.assertEqual(reference_dyck('Input: < { [ ( ) ]'),'} >')
        self.assertEqual(reference_dyck('Input: ( [ ] )'),'')
        for text in ('Input: [ )','Input: >','Input: a','no delimiter'):
            with self.assertRaises(ValueError):
                reference_dyck(text)

    def test_scoring_isolation(self):
        agree=lambda a,b: a.lower().strip()==b.lower().strip()
        x=score(TASKS[0],' true ','True',agree)
        self.assertFalse(x['metric'])
        self.assertTrue(x['folded'])
        self.assertEqual(x['category'],'layout_only')
        x=score(TASKS[2],' yes ','Yes',agree)
        self.assertEqual(x['category'],'official_format')
        self.assertFalse(x['literal'])
        self.assertTrue(x['metric'])
        self.assertEqual(score(TASKS[2],'No','Yes',agree)['category'],'mismatch')

    def test_nonanswers(self):
        def make(error):
            def generate(*_):
                raise error
            return SimpleNamespace(prompt=lambda *args:[[0],[1]],loops=lambda *args:1,
                                   generate=generate)
        for error,expected in [(BudgetError(),'timeout'),(FloatingPointError(),'nonfinite'),
                               (IndexError(),'exception'),(MemoryError(),'exception')]:
            net={'cfg':dict(io={},loops={},max_tokens=20)}
            row,answer=predict(make(error),net,TASKS[0],'',30)
            self.assertIsNone(answer)
            self.assertEqual(row['category'],expected)
            self.assertEqual(summarize([row])['completed'],0)
        net={'cfg':dict(io={},loops={},max_tokens=1)}
        record,_=predict(make(ValueError()),net,TASKS[0],'',30)
        self.assertEqual(record['category'],'context')

    def test_score_counts(self):
        fake=SimpleNamespace(loops=lambda c,n,j:j if c=='dynamic' else 11)
        cfg=dict(layers=[[0,0],[0]],mask='none',max_new=5,max_tokens=33,loops='dynamic')
        self.assertEqual(score_work(fake,cfg,6,2),3*(6**3+7**3+8**3))
        cfg.update(mask='prefix',loops='fixed')
        self.assertEqual(score_work(fake,cfg,6,2),3*11*(36+7+8))
        self.assertIsNone(score_work(fake,cfg,6,5))
        self.assertIsNone(score_work(fake,cfg,33,1))

    def test_observed_size_limits(self):
        saved=json.loads((HERE/'results.json').read_text())['tasks']
        bounds=[saved[t]['synthetic_capacity_bound'] for t in TASKS]
        self.assertGreater(bounds[0]['prompt_tokens'],bounds[0]['limit'])
        self.assertLessEqual(bounds[1]['prompt_tokens'],saved[TASKS[1]]['network']['max_tokens'])
        self.assertGreater(bounds[1]['minimum_closing_characters'],bounds[1]['max_generated_characters'])
        self.assertEqual(bounds[2:], [None,None])

    def test_repeated_or_skipped_indices(self):
        row=dict(i=0,category='literal',metric=True,literal=True,folded=True,
                 cpu_ms=2.,elapsed_ms=2.,task=TASKS[1])
        plan={TASKS[1]:[0,2,240]}
        docs=[dict(phase='test',pins={}),row,row,dict(summary={})]
        with tempfile.TemporaryDirectory(dir=HERE) as directory:
            path=Path(directory)/'log'
            path.write_text('\n'.join(json.dumps(v) for v in docs))
            with self.assertRaises(AssertionError):
                check_log(path,'test',plan)

    def test_local_artifact_reader(self):
        # Tiny fixtures stand in for the official files; never persist real questions.
        with tempfile.TemporaryDirectory(dir=HERE) as directory:
            root=Path(directory)
            tree=root/'example'
            tree.mkdir()
            pins={}
            for task in sources.ORDER:
                raw=(b'def f(): pass' if task==sources.EVAL else
                     json.dumps({'examples':[{'input':'( )','target':'ok'}]}).encode())
                (tree/task).write_bytes(raw)
                pins[task]=dict(repo='org/example',sha=blob_id(raw),path=task)
            index=root/'index'
            index.write_text(json.dumps(pins))
            with patch.object(sources,'DATA_FILE',index):
                entries=sources.collect(root)
                self.assertEqual(entries[TASKS[0]][0]['count'],1)
                (tree/TASKS[0]).write_bytes(b'broken')
                with self.assertRaises(AssertionError):
                    sources.collect(root)

    def test_evidence_consistency(self):
        results=json.loads((HERE/'results.json').read_text())
        pins=json.loads((HERE/'sources.json').read_text())
        extension=json.loads((HERE/'extension.json').read_text())['ranges']
        compare(results,results)
        for task in TASKS:
            src=results['tasks'][task]
            cov=src['coverage']
            n=extension[task][1]
            self.assertEqual(cov['start_index'],0)
            self.assertEqual(cov['end_exclusive'],n)
            self.assertEqual(len(cov['flags']),n)
            self.assertEqual(len(cov['input_tokens']),n)
            self.assertEqual(len(cov['loops']),n)
            self.assertEqual(src['full_corpus']['released'],pins[task]['count'])
            self.assertEqual(cov['flags'].count('E'),src['evaluated']['literal'])
            self.assertEqual(sum(k in 'EF' for k in cov['flags']),src['evaluated']['metric'])
            for metric in ('n','completed','literal','metric','folded','cap'):
                combined=sum(results[p]['summary'][task][metric] for p in ('pilot','extension'))
                self.assertEqual(src['evaluated'][metric],combined)
            if task in TASKS[:2]:
                self.assertEqual(n,pins[task]['count'])
            else:
                self.assertLess(n,pins[task]['count'])


if __name__=='__main__':
    unittest.main()
