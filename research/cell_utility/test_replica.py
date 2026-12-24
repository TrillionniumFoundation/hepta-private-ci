from dataclasses import replace
import hashlib
import unittest

import numpy as np

import replica as r
from prefix import Step, root


def toy():
    # Public synthetic rows isolate algebra and rejection tests from any archive.
    entries, payloads = [], []
    for i in range(8):
        owner = r.SOURCES[i // 4]
        x = (i % 2,) + tuple(int(i == j) for j in range(63))
        row = Step(str(i), str(i), owner, True, x, i, False)
        blob = r.ring.blocks([row], 15).astype("<u2").tobytes()
        payloads.append(blob)
        entries.append((owner, i % 4, 1, root([row.sample]), hashlib.sha256(blob).hexdigest()))
    sums = np.asarray([np.frombuffer(b, dtype="<u2") for b in payloads], dtype=np.int64)
    m = r.Manifest("airline", tuple(entries), root(r.ring.heads(sums.sum(0), 15)),
                   root(r.ring.heads(sums[:4].sum(0), 15)))
    return r.Registry(m, m.identity()), payloads


class ReplicaTests(unittest.TestCase):
    def setUp(self):
        self.start, self.payloads = toy()
        self.epoch = self.start.epoch
        self.after = self.start.approve_withdrawal("claude")
        self.parts = [r.single(self.epoch, i, b) for i, b in enumerate(self.payloads)]
        self.complete = r.State(self.epoch, (tuple(self.payloads[:4]), tuple(self.payloads[4:])))

    def test_laws_and_partition_exercise(self):
        self.assertEqual(r.laws()["triples"], 4913)
        result = r.exercise(self.start, self.payloads)
        self.assertEqual(result["withdrawn"]["rows"], 4)

    def test_unknown_epoch_wrong_domain_and_reordered_roster(self):
        m = self.start.manifest
        for candidate in (replace(m, domain="retail"), replace(m, entries=m.entries[::-1]),
                          replace(m, gpt_only="1"*64)):
            with self.assertRaises(ValueError):
                r.Registry(candidate, self.epoch)
        with self.assertRaises(ValueError):
            self.start.merge(self.complete, replace(self.complete, epoch="2"*64))

    def test_reject_all_partial_subsets_and_count_duplicates_once(self):
        for mask in range(256):
            present = r.State(self.epoch)
            for i in range(8):
                if mask >> i & 1:
                    present = self.start.merge(self.start.merge(present, self.parts[i]), self.parts[i])
            if mask == 255:
                self.assertEqual(self.start.read(present)["rows"], 8)
            else:
                with self.assertRaisesRegex(ValueError, "incomplete"):
                    self.start.read(present)

    def test_reject_reassignment_even_when_every_shard_is_public(self):
        for invalid in (-1, True, 8):
            with self.assertRaises(ValueError):
                r.single(self.epoch, invalid, self.payloads[0])
        for i, b in enumerate(self.payloads):
            for j in range(8):
                if i != j:
                    with self.assertRaises(ValueError):
                        self.start.merge(self.complete, r.single(self.epoch, j, b))

    def test_stale_conflict_rejected_before_tombstone_wins(self):
        tomb = self.after.tombstone("claude")
        retired = self.after.merge(self.complete, tomb)
        for bad in (self.payloads[4][1:], bytes(len(self.payloads[4])), bytearray(self.payloads[4])):
            with self.assertRaises(ValueError):
                self.after.merge(retired, r.single(self.epoch, 4, bad))
        self.assertEqual(self.after.read(retired)["heads"], self.start.manifest.gpt_only)

    def test_unapproved_tombstone_and_incomplete_withdrawal(self):
        notice = self.after.tombstone("claude")
        with self.assertRaisesRegex(ValueError, "unauthorized"):
            self.start.merge(self.complete, notice)
        with self.assertRaisesRegex(ValueError, "stale"):
            self.after.read(self.complete)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.after.read(notice)
        self.assertEqual(self.start.read(self.complete)["heads"], self.start.manifest.joint)

    def test_two_withdrawals_converge_without_readout(self):
        registry = self.after.approve_withdrawal("gpt")
        a, b = [registry.tombstone(name) for name in r.SOURCES]
        result = registry.merge(registry.merge(a, b), self.complete)
        self.assertEqual(result, registry.merge(b, registry.merge(a, self.complete)))
        with self.assertRaisesRegex(ValueError, "empty model"):
            registry.read(result)


if __name__ == "__main__":
    unittest.main()
