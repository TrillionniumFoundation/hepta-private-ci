"""Independent integrity controls for the proposed source index and returned test summaries."""
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest
from check import inspect_tree,verify_execution,evaluate
from port import BASE,ROOT,RECORD,once
from diagnostics import CHILD,PARENT,outer_harness,verify_coverage
from bridge import SIZES,HEADS,SLOTS,layout,scan_all
import re


class Trial(unittest.TestCase):
    def setUp(self):
        folder=RECORD/'LEARN'
        self.meta=json.loads((folder/'TREE.json').read_bytes())
        self.patch=(folder/'COMMON.patch').read_bytes()
        self.learn=json.loads((RECORD/'LEARN.json').read_bytes())
        self.names=inspect_tree(self.meta,self.patch,True)[1]

    def test_complete(self):
        self.assertEqual(evaluate(),json.loads((RECORD/'CHECK.json').read_bytes()))

    def test_no_cross_stage(self):
        earlier=json.loads((RECORD/'INT.json').read_bytes())
        self.assertRaises(ValueError,verify_execution,earlier,self.meta,self.names)

    def test_required_test_missing(self):
        self.learn['new_and_related'].pop()
        self.assertRaises(ValueError,verify_execution,self.learn,self.meta,self.names)

    def test_truncation(self):
        self.assertRaises(ValueError,inspect_tree,self.meta,self.patch[:-1],True)

    def test_substitute_old_path(self):
        k=ROOT+'cell_role.rs'
        self.meta['files'][k]['tree']=BASE['hepta-types/src/cell_role.rs']
        self.assertRaises(ValueError,inspect_tree,self.meta,self.patch,True)

    def test_substitute_revision(self):
        self.meta['robust']=self.meta['main']
        self.assertRaises(ValueError,inspect_tree,self.meta,self.patch,True)

    def test_not_activated(self):
        for key in ['activation','production','workspace_tests']:
            trial=dict(self.learn)
            trial[key]=True
            self.assertRaises(ValueError,verify_execution,trial,self.meta,self.names)

    def test_no_unknown_execution(self):
        for k,v in [('test_args',[]),('listed',0),('temporary_home',False),('persistence_test',True),
                    ('build_medium','tmpfs'),('exact_name','wrong')]:
            trial=deepcopy(self.learn)
            trial['diagnostics'][k]=v
            self.assertRaises(ValueError,verify_execution,trial,self.meta,self.names)

    def test_ignore_partial_retry(self):
        for k,v in [('stop','capacity'),('returncode',-9),('started',0),('sampled_peak_bytes',300<<20)]:
            trial=deepcopy(self.learn)
            trial['diagnostics']['exact'][k]=v
            self.assertRaises(ValueError,verify_execution,trial,self.meta,self.names)

    def test_nested_harness_preserves_outer_child_and_parent(self):
        sample=f'test {CHILD} ... ok\ntest {PARENT} ... \nrunning 1 test\ntest {CHILD} ... ok\n'
        raw,count=outer_harness(sample)
        self.assertEqual(count,1)
        names=re.findall(r'^test (.*?) \.\.\. ok$',raw,re.M)
        self.assertEqual(names,[CHILD,PARENT])
        verify_coverage(names,names,dict(nested_count=count,started=2))
        for invalid in [sample.replace(PARENT,'other'),sample.replace(CHILD,'other'),
                        sample.replace("1 test","2 tests")]:
            self.assertEqual(outer_harness(invalid)[1],0)
        for bad in [names[1:],names+[PARENT],[PARENT,PARENT]]:
            self.assertRaises(ValueError,verify_coverage,names,bad,dict(nested_count=1,started=len(bad)))
        self.assertRaises(ValueError,verify_coverage,names,names,dict(nested_count=2,started=2))

    def test_physical_layout(self):
        report=json.loads((RECORD/'BRIDGE.json').read_bytes())
        self.assertEqual(report['physical'],list(HEADS))
        self.assertEqual(report['mixed'],list(SLOTS))
        self.assertEqual(report['physical_index_for_mixed'],[0,1,2,3,5,4,6])
        self.assertEqual([entry['size'] for entry in report['results']],list(SIZES))
        for entry in report['results']:
            d,n=SIZES[entry['size']]
            for key,value in layout(d,n).items():
                self.assertEqual(entry[key],value)
            self.assertEqual(entry['tensors'],2*(1+4*n+7))
            self.assertEqual([x['successes'] for x in entry['candidates']],list(range(5)))
            self.assertEqual(len(set(x['seven_heads_sha256'] for x in entry['candidates'])),5)
            self.assertEqual(len(set(x['weights_sha256'] for x in entry['candidates'])),5)

    @unittest.skipUnless(os.environ.get('INT_PHYSICAL_ROOT') and os.environ.get('INT_PATCHES'),'requires physical weights')
    def test_verify_actual_tensors(self):
        folder=Path(os.environ['INT_PHYSICAL_ROOT'])
        result=scan_all(folder/'repo',folder/'models',folder/'supplement',Path(os.environ['INT_PATCHES']))
        self.assertEqual(json.loads((RECORD/'BRIDGE.json').read_bytes()),result)

    def test_ambiguous_edit(self):
        self.assertRaises(ValueError,once,'aaaa','aa','bb')
        self.assertRaises(ValueError,once,'aaaa','absent','bb')

    @unittest.skipUnless(os.environ.get('INT_MAIN') and os.environ.get('INT_ROBUST'),'requires pinned Git sources')
    def test_copy_and_apply(self):
        self.assertEqual(evaluate(Path(os.environ['INT_MAIN']),Path(os.environ['INT_ROBUST'])),evaluate())


if __name__=='__main__':
    unittest.main()
