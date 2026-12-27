import unittest

import numpy as np

from . import owner_wire as w, owner_study as study


class OwnerWire(unittest.TestCase):
    def setUp(self):
        self.labels = np.arange(w.NCLASS)
        self.texts = [f"source row {i}" for i in self.labels]
        self.space = w.Space.fixed()
        self.x = self.space.transform(self.texts)

    def packet(self, owner=0, epoch=0, mode="sums", identity=None):
        return w.contribution(mode, owner, epoch, identity or self.space.identity, self.x, self.labels)

    def test_wire_round_trip_and_length(self):
        original = self.packet()
        for blob in (original[:-1], original+b"x", b"", b"\xff"*4):
            with self.assertRaises(ValueError):
                w.unpack(blob)
        for mode in ("rows", "sums"):
            counts, matrix = w.decode(self.packet(mode=mode), mode, self.space)
            self.assertEqual((matrix-self.x).nnz, 0)
            np.testing.assert_array_equal(counts, 1)

    def test_missing_owner_wrong_class_replay_and_retired_model(self):
        state = w.Receiver("sums", 0, self.space, [0, 1])
        with self.assertRaises(ValueError):
            state.accept(self.packet(epoch=1))
        with self.assertRaises(ValueError):
            state.accept(self.packet(identity="obsolete"))
        with self.assertRaises(ValueError):
            state.accept(self.packet(owner=2))
        packet = self.packet()
        state.accept(packet)
        with self.assertRaises(ValueError):
            state.publish()
        with self.assertRaises(ValueError):
            state.accept(packet)
        with self.assertRaises(ValueError):
            state.accept(w.contribution("sums", 0, 0, self.space.identity, self.x*2, self.labels))
        state.accept(self.packet(owner=1))
        np.testing.assert_array_equal(state.publish()[0], 2)
        with self.assertRaises(ValueError):
            state.revoke(w.pack("withdraw", 0, 0, self.space.identity, prior="wrong", scope="row"))
        revoke = w.pack("withdraw", 0, 0, self.space.identity, prior=w.c.digest(packet), scope="owner")
        state.revoke(revoke)
        with self.assertRaises(ValueError):
            state.publish()
        with self.assertRaises(ValueError):
            state.revoke(revoke)
        self.assertNotIn(0, state.messages)
        current = w.Receiver("sums", 1, self.space, [1], state)
        np.testing.assert_array_equal(current.publish()[0], 1)

    def test_nonfinite_and_bad_dimension(self):
        corrupted = self.x.copy()
        corrupted.data[0] = np.nan
        state = w.Receiver("rows", 0, self.space, [0])
        for values in (corrupted, self.x[:, :-2]):
            with self.assertRaises(ValueError):
                state.accept(w.matrix_packet("rows", 0, 0, self.space.identity, values, self.labels))

    def test_shared_dictionary_and_single_record_update(self):
        data = {0: (["unique_signature"]+self.texts, np.r_[0, self.labels]), 1: (self.texts, self.labels)}
        test = (self.texts, self.labels)
        for shared in (False, True):
            root, initial = study.one(data, shared, "initial", test)
            reports = dict(initial=initial)
            for scope in ("row", "owner"):
                _, update = study.one(data, shared, scope, test, root)
                _, recollect = study.one(data, shared, scope, test, root, cached=False)
                self.assertEqual(update["accuracy"], recollect["accuracy"])
                self.assertEqual(update["methods"]["sums"]["decision_errors"], 0)
                self.assertEqual(update["stale"]["max_score_error"] > 1e-12, shared)
                if shared:
                    self.assertGreater(update["stale"]["obsolete_terms"], 0)
                else:
                    self.assertEqual(update["stale"]["affected_training_rows"], 0)
                reports[scope] = update
            total = study.budgets(reports)
            self.assertGreater(total["replicas"]["paths"]["row"]["sums"],
                               total["central"]["paths"]["row"]["sums"])

    def test_stale_frequency_and_missing_source(self):
        msg = w.df_packet(0, 0, self.texts)
        with self.assertRaises(ValueError):
            w.merge_df({0: msg}, [0], 1)
        with self.assertRaises(ValueError):
            w.merge_df({0: msg}, [0, 1], 0)

    def test_balanced_sources(self):
        labels = np.arange(120).repeat(100)
        groups = study.partition([(["x"]*len(labels), labels)])
        self.assertEqual(len(groups), 12)
        for _, y in groups.values():
            self.assertEqual(len(y), 1000)
            self.assertGreaterEqual(np.bincount(y).min(), 8)
            self.assertLessEqual(np.bincount(y).max(), 9)
