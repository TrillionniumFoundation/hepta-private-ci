"""Internal checks on existing receipts only. Never starts a service or computes a prediction."""
from copy import deepcopy
from pathlib import Path
import runpy
import unittest

here = Path(__file__).resolve().parent
m = runpy.run_path(str(here / 'verify87.py'))
load = lambda name: m['js']((here / name).read_bytes())
launches = load('launches87.json')
saved = load('verified87.json')


class Consistency(unittest.TestCase):
    def test_sums(self):
        self.assertEqual(m['summarize'](launches, saved['records']), saved)
        yes, no = saved['totals']['passed'], saved['totals']['failed']
        self.assertEqual(13 * yes + 4 * no, saved['totals']['chain_cli_calls'])
        self.assertEqual([(r['h_exit'], r['test_exit']) for r in saved['records'] if not r['linked']],
                         [(1, 101), (1, 101)])

    def test_evidence_fields(self):
        for name, launch in launches.items():
            for i in range(len(launch['records'])):
                with self.subTest(attempt=name, missing_row=i):
                    incomplete = deepcopy(launch)
                    incomplete['records'].pop(i)
                    with self.assertRaises(ValueError):
                        m['validate_launch'](name, incomplete)

    def test_keep_failed_attempts(self):
        rows = [r for r in saved['records'] if r['linked']]
        with self.assertRaises(ValueError):
            m['summarize'](launches, rows)

    def test_same_input_separate_run(self):
        rows = deepcopy(saved['records'])
        rows[0]['relay_report_sha256'], rows[1]['relay_report_sha256'] = (
            rows[1]['relay_report_sha256'], rows[0]['relay_report_sha256'])
        with self.assertRaises(ValueError):
            m['summarize'](launches, rows)

    def test_ephemeral_result_stays_pending(self):
        rows = deepcopy(saved['records'])
        probe = next(r for r in rows if r['case'] == 'dispatch')
        self.assertEqual(probe['isolated_copy_exit'], 1)
        probe['terminal_recovered_from_copy'] = True
        with self.assertRaises(ValueError):
            m['summarize'](launches, rows)

    def test_regrant_is_separate_from_revocation(self):
        rows = deepcopy(saved['records'])
        ordinary = next(r for r in rows if r['case'] == 'fifth' and r['linked'])
        self.assertIsNone(ordinary['rev5_replay_denied'])
        ordinary['rev5_replay_denied'] = True
        with self.assertRaises(ValueError):
            m['summarize'](launches, rows)

    def test_extra_revocation(self):
        rows = deepcopy(saved['records'])
        hit = [r for r in rows if r.get('rev5_replay_denied') is True]
        self.assertEqual([r['name'] for r in hit], ['native86revoke'])
        self.assertEqual(hit[0]['test_binary_sha256'], rows[-1]['test_binary_sha256'])
        hit[0]['rev5_replay_denied'] = None
        with self.assertRaises(ValueError):
            m['summarize'](launches, rows)

    def test_source_bound(self):
        old = m['expected_trace']('fifth', True)
        new = m['expected_trace']('revoked', True)
        self.assertEqual(old[:-1], new[:-3])
        self.assertEqual(old[-1], new[-1])
        self.assertEqual(len(new), len(old) + 2)


if __name__ == '__main__':
    unittest.main()
