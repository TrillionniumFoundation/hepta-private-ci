"""No original code required."""
import unittest
import json
from hashlib import sha1
from pathlib import Path

from legacy import ROWS, verify, check_records
from rootcheck import tree_id
from overlap import HERE, repeated, subblocks, norm, check_results
from full import summarize


class AuditTest(unittest.TestCase):
    def test_ledger(self):
        check_records()
        check_results()
        self.assertEqual(708, sum((len(r['offsets'])+1)//2 for r in ROWS))
        with self.assertRaises(ValueError):
            verify(ROWS[0], bytes(ROWS[0]['size']))
        with self.assertRaises(ValueError):
            verify(ROWS[0], b'wrong size')

    def test_tree(self):
        self.assertEqual(tree_id([]), '4b825dc642cb6eb9a060e54bf8d69288fbee4904')
        a = [['040000', 'a', 'a'*40], ['100644', 'a.txt', 'b'*40]]
        raw = b'100644 a.txt\0' + bytes.fromhex('b'*40) + b'40000 a\0' + bytes.fromhex('a'*40)
        self.assertEqual(tree_id(a), sha1(b'tree %d\0' % len(raw) + raw).hexdigest())
        with self.assertRaises(ValueError):
            tree_id(a + a[:1])

    def test_block(self):
        self.assertEqual(norm(b'09  10\t 11\r\n#'), b'# # # #')
        docs = [[bytes([128+i])*385, bytes([1+i])*385] for i in range(51)]
        # Repeated bytes in 0x30..0x33 normalize identically. Avoid that in this fixture.
        for i in range(51):
            docs[i][1] = bytes([70+i])*385
        docs[7][1] = docs[21][0]
        docs[3][1] = docs[2][1]
        docs[11][1] = b'x'*380 + b'1\t  2'
        docs[10][0] = b'x'*380 + b'3   7'
        report = repeated(docs, 0)['all']['marked']
        self.assertEqual([3, 4, 4], [report[s] for s in ('raw', 'normalized', 'either')])
        self.assertEqual([1, 2, 1], [report[s] for s in ('raw_pilot', 'raw_other_scored', 'raw_other_project')])

    def test_shifted(self):
        docs = [[bytes([150+i])*385, bytes([70+i])*385] for i in range(51)]
        docs[5][1] = bytes([75])*65 + b'!'*80 + bytes([75])*240
        docs[5][0] = b'!'*80 + bytes([155])*305
        docs[19][0] = bytes([169])*305 + b'!'*80
        docs[7][1] = bytes([77])*321 + b'?'*64
        docs[7][0] = b'?'*63 + bytes([157])*322
        raw = subblocks(docs, 64)['all']
        for name in ('own_pilot', 'own_earlier', 'external_file', 'other_project', 'any_other_window'):
            self.assertEqual([1, 80, 64, 0], [raw[name][k] for k in ('windows','byte_union','initial','tail')])
        self.assertEqual(raw['own_future']['byte_union'], 0)

    def test_recorded(self):
        summary = json.loads((HERE / 'SUMMARY.json').read_bytes())
        pairs = json.loads((HERE / 'FULL.json').read_bytes())
        self.assertEqual(summarize(pairs), summary)
        self.assertEqual(summary['whole_raw']['all']['windows'], 255)
        self.assertEqual(summary['whole_raw']['transfer']['windows'], 169)
        self.assertEqual(summary['whole_raw']['transfer']['transfer_in_development'], 3)
        old = json.loads((HERE / 'OVERLAP.json').read_bytes())
        self.assertEqual(old['complete']['all']['marked']['either'], 1)
        self.assertEqual(old['exact_substrings']['64']['transfer']['any_other_window']['windows'], 98)


if __name__ == '__main__':
    unittest.main()
