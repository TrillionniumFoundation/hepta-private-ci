"""Offline regression checks over the retained experiment record."""
import copy
import json
import os
from pathlib import Path
import unittest
from build import adapt, verify, wdigest
from package import suffix
from reconcile import DATA, audit_sources, record, validate_report
from run import HERE, sources
from tie import tie
from trial import events, weight_bytes

REPO = Path(os.environ.get('WITNESS_REPO', HERE.parents[2]))
CODEX = Path(os.environ.get('WITNESS_CODEX', REPO/'codex-rs'))
AGENT = Path(os.environ.get('WITNESS_AGENT', CODEX/'hepta-agentd/src'))


class Guard(unittest.TestCase):
    def test_tie(self):
        actual=tie(REPO)
        self.assertEqual(actual,record(DATA/'TIE.json'))
        for case in actual['cases']:
            self.assertEqual(case['old_q24'],case['new_q24'])
            self.assertFalse(case['direct_gate'])
            self.assertTrue(case['readonly_gate'])

    def test_model(self):
        self.assertEqual(wdigest(weight_bytes()),'e402c0686e150abfb464ad3e4b0de62acf3f2eb25449d9434473e361debf335c')
        for i in range(1,6):
            self.assertTrue(events(i).startswith(events(i-1)))
            self.assertEqual(len(events(i)),256*i)

    def test_adaptation(self):
        original=sources(REPO,AGENT)
        changed=adapt(original,(HERE/'guard.rs').read_text())
        self.assertEqual({k for k in original if original[k]!=changed[k]}, {'host.rs','witness.rs'})
        original['neuron_runtime.rs']+=' '
        with self.assertRaises(ValueError):
            adapt(original,(HERE/'guard.rs').read_text())

    def test_sources(self):
        w=record(DATA/'RUST.json')
        self.assertEqual(audit_sources(REPO,AGENT,CODEX,w)['source_cross_checks'],11)

    def test_breakpoints(self):
        w=record(DATA/'RUST.json')
        r=validate_report(w)
        self.assertEqual((r['refused'],r['sigkill'],r['resumed']), (39,5,3))

    def test_bad_log(self):
        w=record(DATA/'RUST.json')
        for path, value in [(('steps',0,'preflight','old'),'stale'),
                           (('steps',2,'actual','calls'),1), (('steps',2,'crashes'),[-9]),
                           (('steps',3,'actual','identity'),'a'*64),
                           (('steps',3,'refusals'),[]), (('steps',0,'journal_unchanged'),False),
                           (('clean','frame'),'b'*64), (('authority',),True)]:
            raw=copy.deepcopy(w)
            section=raw
            for k in path[:-1]:
                section=section[k]
            section[path[-1]]=value
            with self.assertRaises(ValueError):
                validate_report(raw)


if __name__=='__main__':
    unittest.main()
