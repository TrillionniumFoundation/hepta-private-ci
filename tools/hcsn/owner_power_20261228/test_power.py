"""Run from the research tree with the pinned model and Rust source environment variables."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest

from emit import portable,program
from lab import PHASES,MODS,inspect
from audit import REPORT,validate,independent,budgets
from oracle import raw_digest


class LocalEvidence(unittest.TestCase):
    def setUp(self):
        self.r=json.loads((REPORT/'LOCAL.json').read_bytes())

    def test_signals(self):
        rows=self.r['interrupted']
        self.assertEqual([x['point'] for x in rows],PHASES)
        self.assertEqual([x['signal_exit'] for x in rows],[-9]*9)
        self.assertEqual([x['concurrent'] for x in rows],[75]*9)
        self.assertEqual([x['reboot'] for x in rows],['linked']*3+['confirmed']*4+['finished-before']*2)

    def test_directory_flush(self):
        self.assertEqual([v for x in self.r['interrupted'] if (v:=x['modeled_loss_of_unflushed_link'])],
                         ['linked','confirmed'])

    def test_contention(self):
        self.assertEqual(self.r['simultaneous'],[dict(entrants=5,winners=1,conflicts=4,repeat='finished-before')]*3)

    def test_negative_cases(self):
        self.assertEqual(self.r['negative'],[[k,'unconfirmed'] for k in MODS])
        self.assertEqual(self.r['header_only'],'repeat-required')
        self.assertFalse(self.r['authority'])

    def test_counterexample(self):
        self.assertFalse(self.r['whole_domain_rollback_detection'])
        self.assertEqual(self.r['entire_old_snapshot'],'linked')
        self.assertFalse(self.r['physical_host_power_cut'])

    def test_barrier_closure(self):
        from barriers import model
        m=json.loads(json.dumps(model()))
        self.assertEqual(m,json.loads((REPORT/'BARRIERS.json').read_bytes()))
        self.assertIsNone(m['baseline']['counterexample'])
        self.assertEqual(m['baseline']['completed_without_more_faults'],5)
        self.assertTrue(all(r['counterexample'] for r in m['mutants']))

    def test_memory_cutoff(self):
        bound=2*403296368+(1<<30)
        row=dict(stage='startup',host=bound,group=bound,required=bound,visible=1)
        budgets([row],['startup'],2)
        self.assertRaises(ValueError,budgets,[dict(row,host=bound-1)],['startup'],2)
        self.assertRaises(ValueError,budgets,[dict(row,group=bound-1)],['startup'],2)


@unittest.skipUnless(os.environ.get('POWER_MODELS') and os.environ.get('POWER_SUPPLEMENT'),'requires 0.1B artifacts')
class ProcessTrials(unittest.TestCase):
    def setUp(self):
        self.models=Path(os.environ['POWER_MODELS'])
        self.supplement=Path(os.environ['POWER_SUPPLEMENT'])

    def test_real_local_processes(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            observed=inspect(Path(name),self.models,self.supplement)
            self.assertEqual(observed,json.loads((REPORT/'LOCAL.json').read_bytes()))

    def test_frozen_job(self):
        body=portable(self.models)
        compile(body,'<suffix>','exec')
        self.assertEqual(raw_digest(body).hex(),'2882a76afe09fcbb5952a7355f120668501af4bca969ce9f4599c463b7f890fc')
        self.assertIn('pass_fds=(self.fd,self.lock)',program(self.models))


@unittest.skipUnless(all(os.environ.get(k) for k in ('POWER_MODELS','POWER_AGENT','POWER_NEURON','POWER_SUPPLEMENT')),
                     'requires pinned Rust sources and tensor artifacts')
class RustEvidence(unittest.TestCase):
    def setUp(self):
        self.r=json.loads((REPORT/'POWER.json').read_bytes())
        self.sources=tuple(Path(os.environ[name]) for name in ('POWER_MODELS','POWER_AGENT','POWER_NEURON'))

    def test_qualified_record(self):
        proof=independent(self.r,*self.sources,Path(os.environ['POWER_SUPPLEMENT']))
        self.assertEqual(proof,json.loads((REPORT/'VERIFIED.json').read_bytes()))

    def test_overlap(self):
        from relation import correlate
        self.assertEqual(correlate(),json.loads((REPORT/'RELATION.json').read_bytes()))

    def test_supervisor_import(self):
        from mutations import modify
        found=modify(self.r,*self.sources,Path(os.environ['POWER_SUPPLEMENT']))
        self.assertEqual(found,json.loads((REPORT/'MUTATIONS.json').read_bytes()))

    def test_assert_mutations(self):
        for name in ('pending','observations','inputs','patch'):
            self.assertRaises(ValueError,validate,dict(self.r,**{name:'00'*32}),*self.sources)

    def test_missing_record(self):
        for name in ('committed','intents','lock_probes','builds'):
            self.assertRaises(ValueError,validate,dict(self.r,**{name:self.r[name][:-1]}),*self.sources)

    def test_wrong_reconciliation(self):
        for field in ('calls','frame','anchor','journal'):
            bad=deepcopy(self.r)
            bad['committed'][7][field]=9 if field=='calls' else '00'*32
            self.assertRaises(ValueError,validate,bad,*self.sources)
        bad=deepcopy(self.r)
        bad['committed'][8]['calls']=1
        self.assertRaises(ValueError,validate,bad,*self.sources)


if __name__=='__main__':
    unittest.main()
