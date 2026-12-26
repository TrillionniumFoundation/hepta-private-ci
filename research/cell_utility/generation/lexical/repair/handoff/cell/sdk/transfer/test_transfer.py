"""Synthetic scoring checks and a training-only protocol rehearsal."""
import json
import os
from pathlib import Path
import unittest

from .metrics import ceiling, sample_weights, score, semantics, targets
from .roster import HERE, signature, ACCOUNT


class Transfer(unittest.TestCase):
    def test_group(self):
        w = sample_weights([0, 0, 0, 1], [2, 2, 2, 3])
        self.assertEqual(w["group"], [1, 1, 1, 3])
        self.assertEqual(score([0, 0, 0, 1], [1, 1, 1, 1], w["group"])["hits"], 3)
        self.assertEqual(ceiling([0, 0, 0, 1], w["group"], [1]*4, 1)["hits"], 3)

    def test_unknown(self):
        task = {"evaluation_criteria": {"actions": [{"name": "x"}, {"name": "z"},
                      {"name": "a", "requestor": "user"}], "reward_basis": ["ENV_ASSERTION"],
                      "env_assertions": []}}
        self.assertEqual(targets([task], ["x", "y"]), ([5], 3))
        got = semantics([task], ["x", "y"])
        self.assertEqual((got["missing_role"], got["unseen_method"], got["user"]), (2, 1, 1))

    def test_exclusion(self):
        k = [("turn_data_off", {}), ("set_data_usage", {"n": 0})]
        other = [("enable_roaming", {}), ("turn_data_off", {})]
        self.assertEqual(signature(k, ACCOUNT), signature(other, ACCOUNT))
        self.assertNotEqual(signature(k, ACCOUNT), signature(other+[("turn_data_off", {})], ACCOUNT))
        p = json.loads((HERE/"panel.json").read_text())
        self.assertEqual(p["remaining"], [1172, 1005, 70])
        self.assertEqual(sum(int(k)*v for k, v in p["size_histogram"].items()), 70)

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1" and os.environ.get("HEPTA_MMS_TEST_REPO"),
                         "local opt-in SDK with public training fixtures")
    def test_train_protocol(self):
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        from types import SimpleNamespace
        from unittest.mock import patch
        from host.native_cell.exercise import offline
        from ..observation.study import Pipe
        from ..observation.fixture import Fixtures, reason
        from . import endpoint, study
        repo = Path(os.environ["HEPTA_MMS_TEST_REPO"])
        data = Fixtures(repo, "train")
        rows = [next(t for t in data.items if data.reasons[reason(t)] == k) for k in (2, 3)]
        incoming, outgoing = os.pipe()
        receive, send = os.pipe()
        with (os.fdopen(incoming, "rb") as c_in, os.fdopen(outgoing, "wb") as p_out,
              os.fdopen(receive, "rb") as p_in, os.fdopen(send, "wb") as c_out,
              patch.object(study, "N", 2), patch.object(endpoint, "N", 2),
              patch.object(endpoint, "Fixtures", return_value=data),
              patch.object(endpoint, "gather", return_value=(rows, [0, 1], json.loads((HERE/"panel.json").read_text())))):
            def push(raw):
                c_out.write(raw)
                c_out.flush()

            def simulate():
                try:
                    return endpoint.run(repo, c_in.read, push)
                finally:
                    c_out.close()
            pipe = Pipe(SimpleNamespace(stdin=p_out, stdout=p_in))
            with ThreadPoolExecutor(max_workers=1) as pool:
                job = pool.submit(simulate)
                try:
                    with offline():
                        report = asyncio.run(study.program(pipe, "test", {}))
                finally:
                    p_out.close()
                summary = job.result()["summary"]
            self.assertEqual(summary["checks"]["ur_projection"], 2)
            self.assertEqual(report["operations"]["deny"]["denied"], 2)
            self.assertEqual(summary["calls"]["two"], 6)
            self.assertEqual(summary["parts"]["all"]["weight"], 2)
