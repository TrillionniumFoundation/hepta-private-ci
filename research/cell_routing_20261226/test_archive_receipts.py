import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from archive_receipts import PINS, audit, choose, native_receipt, parse
from head_profile import Q, evaluate_checked
from native_dispatch import row
from test_dispatch_journal import make, item


class Archive(unittest.TestCase):
    def test_split_receipts(self):
        p = make()
        name, batch = item(p)
        key, inner, logits = native_receipt(p, name, batch)
        _, (_, action) = evaluate_checked(p.router, batch)
        self.assertEqual(logits, (Q, -Q))
        self.assertEqual(inner["model_receipt_digest"], action.hex())
        self.assertNotEqual(key, inner["model_receipt_digest"])
        self.assertEqual(inner["propensity_micros"], 1000000)
        self.assertEqual(inner["selected_edge_id"], "one")

    def test_margins_and_semantics(self):
        self.assertIsNone(choose((Q, Q, 0), False))
        self.assertIsNone(choose((0, Q), True))
        self.assertEqual(choose((0, Q), False), 1)
        p = make()
        d = dict(profile="hepta.native.cell-circuit.v2", generation=p.router.epoch,
                 encoder_digest=p.router.encoder.hex(), input_schema="in", output_schema="out",
                 router=row(p.router), branches=[dict(edge_id=k, head=row(h)) for k, h in p.edges],
                 abstain_edge=p.defer, minimum_margin_q24=0, selection_rule="first_maximum",
                 cases=[dict(request_id="a", features_q24=[Q])])
        self.assertEqual(parse(json.dumps(d))[1], p)
        for updates in ({"minimum_margin_q24": 1}, {"encoder_identity": "x"},
                        {"cases": d["cases"]*2}, {"cases": []},
                        {"router": dict(d["router"], expected_head_digest="00"*32)}):
            with self.assertRaises(ValueError):
                parse(json.dumps(dict(d, **updates)))

    def test_input_identity(self):
        with TemporaryDirectory() as folder:
            name = Path(folder)/next(iter(PINS))
            name.write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "archive pin"):
                audit(name)


if __name__ == "__main__":
    unittest.main()
