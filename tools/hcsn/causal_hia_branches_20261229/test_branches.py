"""Structural checks only. No requests or private caches."""
import copy
import unittest
from branch_audit import read, audit


class TestFreeze(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roots = read('ROOTS.json')
        cls.scans = read('SCANS.json')

    def test_report(self):
        self.assertEqual(audit(self.roots, self.scans), read('REPORT.json'))

    def test_alias(self):
        altered = copy.deepcopy(self.roots)
        altered['repositories'][0]['commits'][0][2] += 1
        with self.assertRaises(ValueError):
            audit(altered, self.scans)

    def test_drop_claim(self):
        altered = copy.deepcopy(self.scans)
        altered['proof'].pop()
        with self.assertRaises(ValueError):
            audit(self.roots, altered)

    def test_double_credit(self):
        altered = copy.deepcopy(self.scans)
        altered['proof'].append(altered['proof'][0])
        with self.assertRaises(ValueError):
            audit(self.roots, altered)

    def test_shared(self):
        members = {}
        for repo in self.roots['repositories']:
            for _, commit, _, root in repo['commits']:
                for j in self.roots['roots'][root][1]:
                    slug = self.roots['catalog'][j]
                    members.setdefault(slug, {}).setdefault(repo['name'], []).append(commit)
        shared = {k: v for k, v in members.items() if len(v) > 1}
        recorded = read('SHARED.json')
        self.assertEqual(len(recorded), len(shared))
        for row in recorded:
            owners = shared.pop(row['sha'])
            self.assertEqual(row['sources'], [dict(repo=name, first_commit=v[0], commits=len(v))
                                              for name, v in owners.items()])
        self.assertFalse(shared)

    def test_unresolved(self):
        altered = copy.deepcopy(self.scans)
        row = altered['proof'].pop()
        altered['miss'].extend([self.roots['catalog'][i], 'simulated'] for i in row[2])
        report = audit(self.roots, altered)
        self.assertGreater(report['unverified_directories'], read('REPORT.json')['unverified_directories'])
        self.assertGreater(report['unchecked_heads'], read('REPORT.json')['unchecked_heads'])


if __name__ == '__main__':
    unittest.main()
