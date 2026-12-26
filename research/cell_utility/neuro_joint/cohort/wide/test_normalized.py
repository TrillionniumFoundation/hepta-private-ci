"""The supplement only tokenizes the historical method verb."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from prefix import root
from .fit import method_history
from .normalized import audit_both, methods, verb_code
from .scoring import LAYERS, PRIMARY


class Supplement(unittest.TestCase):
    def test_dictionary_unchanged(self):
        for value, expected in (("FindMovies", 0), ("find_movies", 0), ("BookAppointment", 3),
                                ("TransferMoney", 4), ("ReserveTable", 6), ("BuyTicket", 6)):
            self.assertEqual(verb_code(value), expected)

    def test_normalized_history(self):
        turns = []
        for service, method in (("a", "SearchHotel"), ("b", "BookHouse"),
                                ("a", "TransferMoney"), ("b", "GetWeather")):
            turns += [dict(speaker="USER"), dict(speaker="SYSTEM", frames=[
                      dict(service=service, service_call=dict(method=method))])]
        row = dict(turns=turns)
        self.assertEqual(method_history(row), [("a", 7), ("b", 7), ("a", 7)])
        batch = SimpleNamespace(names=["a", "b"], group=np.zeros(3), phase=np.zeros(3),
                                service=np.array([0, 1, 0]), info=dict(files=root({"file": "hash"})))
        with patch("neuro_joint.cohort.wide.normalized.documents", return_value=[("file", "hash", [row])]):
            codes = methods(None, "dev", batch)
        self.assertEqual(codes.tolist(), [0, 3, 4])

    def test_combined_audit(self):
        c = dict(gain=.002, wins=4, by_source=[.002]*4)
        layer = dict(coverage=dict(sources=4), brier={"x_pool": .1}, comparisons={k:c for k in PRIMARY})
        panels = {s:dict(layers={k:layer for k in LAYERS}) for s in ("dev", "test")}
        out = audit_both(dict(panels=panels), panels)
        self.assertTrue(out["test"]["switch_known"]["raw"]["pooled"]["passed"])
        self.assertAlmostEqual(out["dev"]["stable_known"]["normalized"]["direct"]["lower"], .002)
