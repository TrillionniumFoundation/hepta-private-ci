"""Synthetic prefixes and byte costs; no archive results."""
from itertools import product
import unittest

from .policy import Monitor, ARMS, frequency, match_config
from .data import config
from .ipc import bitstream, status, receiver
from .study import exercise


class Synthetic(unittest.TestCase):
    def test_bound(self):
        for outcomes in product((True, False), repeat=9):
            model = Monitor("first", 3)
            for k, error in enumerate(outcomes):
                model.open()
                before = model.count["false"]
                result = model.propose((13,))
                self.assertEqual(result, int(before < 1+k//3))
                model.update((error,))
                self.assertLessEqual(model.count["false"], 1+k//3)
                self.assertEqual(model.count["alerts"], model.count["hits"]+model.count["false"])

    def test_batch_and_role(self):
        self.assertIsNone(match_config(255))
        self.assertFalse(match_config(4))
        self.assertTrue(match_config(5))
        data = dict(environment_info=dict(tool_defs=None, domain_name="telecom"),
                    agent_info=dict(implementation="llm_agent_solo"), user_info=dict(implementation="dummy_user"))
        self.assertEqual(config(data), 1)
        data["user_info"]["implementation"] = "user_simulator"
        self.assertEqual(config(data), 255)
        for role, expected in ((True, 0), (False, 1), (None, 1)):
            trial = Monitor("role", 0, role)
            trial.open()
            self.assertEqual(trial.propose((13, 13)), expected)
            trial.update((False, False))
            trial.open()
            self.assertEqual(trial.propose((13,)), 1 if role is False else 0)
            trial.update((True,))
        example = (((1, 0), (1, 0)), ((1, 1),))
        counts = frequency([example])
        self.assertEqual(counts[4:8], (2, 2, 1, 0))

    def test_complete_feedback(self):
        model = Monitor("feedback", 16)
        model.open()
        self.assertEqual(model.propose((13,)), 1)
        model.update((False,))
        for _ in range(15):
            model.open()
            self.assertEqual(model.propose((13,)), 0)
            model.update((True,))
        self.assertEqual(model.entries[52], 16)
        model.open()
        self.assertEqual(model.propose((13,)), 1)
        model.update((True,))
        self.assertEqual(model.count["hits"], 1)

    def test_real_pipe(self):
        trial = (((1, 0), (1, 1)), ((1, 0),), ((13, 1),))
        records = ((trial, (), trial),)
        long = (True, False)*40
        self.assertEqual(status(bitstream(long), len(long)), long)
        with receiver() as pipe:
            pipe.setup(tuple(str(i) for i in range(13)))
            for name in ARMS:
                packet = [] if name in ("role", "fallback", "feedback", "none", "first",
                                        "unknown", "repeat", "either", "open") else [(1, 4, frequency([trial]))]
                report = exercise(name, 4, records, packet, 16, pipe)
                self.assertEqual(report["counts"]["calls"], 8)
                self.assertEqual(report["counts"]["errors"], 4)
                self.assertEqual(report["wire"]["parts"]["feedback"], 6)
                self.assertEqual(report["wire"]["parts"]["requests"], 14)
