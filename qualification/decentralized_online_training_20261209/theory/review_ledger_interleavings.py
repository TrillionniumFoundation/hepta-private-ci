#!/usr/bin/env python3
"""Independent fault/interleaving checks, outside the implementation test suite."""
from fractions import Fraction as F
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile

ROOT = Path('/workspace/scratch/0910c60e5b05/Trillionnium-Chain')
sys.path.insert(0, str(ROOT / 'scripts'))
import dev_clustered_usefulness as m


def sha(text):
    return hashlib.sha256(str(text).encode()).hexdigest()


def terms():
    return m.MixtureTerms(sha('parent'), sha('candidate'), sha('sample'), sha('rule'),
                          cost_weight=F(0), minimum_clusters=1, maximum_clusters=100)


def rows(member):
    return (m.Measurement(member, m.Interval(F(1), F(1)), m.Interval(F(0), F(0)),
                          m.Interval(F(0), F(0)), m.Interval(F(0), F(0))),)


def transaction_mid_update_crash():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'crash.sqlite'
        l = m.MixtureEvidenceLedger.create(path)
        tid = l.reserve(terms())
        cid, mid = sha('cluster'), sha('member')
        l.commit_cluster(tid, cid, (mid,))
        before = l.observation(tid)
        l.close()
        child = '''
import os
from fractions import Fraction as F
import dev_clustered_usefulness as m
class ExitAfterMixtureUpdate(m.MixtureEvidenceLedger):
    def advance_wealth(self, trial, terms, lower):
        value = super().advance_wealth(trial, terms, lower)
        os._exit(78)
l = ExitAfterMixtureUpdate(PATH)
row = m.Measurement(MEMBER, m.Interval(F(1),F(1)), m.Interval(F(0),F(0)),
                    m.Interval(F(0),F(0)),m.Interval(F(0),F(0)))
l.complete_cluster(TRIAL,CLUSTER,(row,))
'''.replace('PATH', repr(str(path))).replace('MEMBER', repr(mid)).replace('TRIAL', repr(tid)).replace('CLUSTER', repr(cid))
        env = dict(os.environ, PYTHONPATH=str(ROOT / 'scripts'))
        result = subprocess.run([sys.executable, '-c', child], env=env,
                                capture_output=True, timeout=15)
        assert result.returncode == 78, result.stderr.decode()
        l = m.MixtureEvidenceLedger(path)
        after = l.observation(tid)
        pending = l.db.execute('SELECT state FROM clusters WHERE id=?', (cid,)).fetchone()[0]
        assert before == after and pending == 'pending'
        completed = l.complete_cluster(tid, cid, rows(mid))
        replayed = l.complete_cluster(tid, cid, rows(mid))
        assert completed == replayed and completed['closed_clusters'] == 1
        l.close()
        return {'status': 'passed', 'child_exit': 78, 'all_account_state_rolled_back': True,
                'pending_intent_preserved': True, 'cold_completion_applied_once': True}


def reserve_failure_rollback():
    class FailAfterMixtureInsert(m.MixtureEvidenceLedger):
        def initialize_trial(self, tid):
            super().initialize_trial(tid)
            raise ValueError('injected-after-mixture-insert')
    with tempfile.TemporaryDirectory() as tmp:
        l = FailAfterMixtureInsert.create(Path(tmp) / 'reserve.sqlite')
        try:
            l.reserve(terms())
        except ValueError as e:
            assert str(e) == 'injected-after-mixture-insert'
        else:
            raise AssertionError('injection did not execute')
        assert l.budget_observation()['allocated_candidates'] == 0
        counts = {table: l.db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                  for table in ('trials', 'mixture_state', 'clusters', 'members')}
        assert all(v == 0 for v in counts.values())
        l.close()
        return {'status': 'passed', 'all_table_counts': counts, 'risk_ordinal_unchanged': True}


def read_snapshot_interleaving():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'snapshot.sqlite'
        l = m.MixtureEvidenceLedger.create(path)
        l.db.execute('PRAGMA journal_mode=WAL')
        other = m.MixtureEvidenceLedger(path)
        tid = l.reserve(terms())
        cid, mid = sha('snapshot-cluster'), sha('snapshot-member')
        l.commit_cluster(tid, cid, (mid,))
        original = l.state_observation
        triggered = False
        def injected(trial):
            nonlocal triggered
            if not triggered:
                triggered = True
                other.complete_cluster(tid, cid, rows(mid))
            return original(trial)
        l.state_observation = injected
        try:
            observed = l.observation(tid)
            outcome = {'status': 'no_false_mismatch', 'closed': observed['closed_clusters']}
        except ValueError as e:
            assert str(e) == 'MIXTURE_STATE_COUNT'
            outcome = {'status': 'reproduced_valid_state_false_rejection', 'exception': str(e)}
        finally:
            l.state_observation = original
        coherent = l.observation(tid)
        assert coherent['closed_clusters'] == 1
        l.close()
        other.close()
        outcome['next_coherent_read_closed'] = coherent['closed_clusters']
        outcome['interleaving'] = 'another legal connection completes after trials SELECT and before mixture SELECT'
        return outcome


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path,
                        default=Path(__file__).with_name('ledger_review_after_fix.json'))
    args = parser.parse_args()
    result = {'source_sha256': hashlib.sha256((ROOT / 'scripts/dev_clustered_usefulness.py').read_bytes()).hexdigest(),
              'mid_transaction_process_exit': transaction_mid_update_crash(),
              'reserve_hook_failure': reserve_failure_rollback(),
              'read_snapshot_interleaving': read_snapshot_interleaving()}
    out = args.output
    out.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
